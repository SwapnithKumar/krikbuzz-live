import logging
import threading
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


_engine = None
_session_factory: sessionmaker[Session] | None = None
_db_init_lock = threading.Lock()


def build_engine(database_url: str):
    kwargs: dict[str, Any] = {"pool_pre_ping": True, "future": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    else:
        kwargs["pool_size"] = 10
        kwargs["max_overflow"] = 20

    engine = create_engine(database_url, **kwargs)

    if database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def init_db(database_url: str | None = None) -> None:
    global _engine, _session_factory
    url = database_url or get_settings().database_url
    with _db_init_lock:
        if _engine is not None:
            _engine.dispose()
        _engine = build_engine(url)
        _session_factory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)


def get_engine():
    if _engine is None:
        with _db_init_lock:
            if _engine is None:
                init_db_url = get_settings().database_url
                global _session_factory
                globals()["_engine"] = build_engine(init_db_url)
                _session_factory = sessionmaker(
                    bind=globals()["_engine"], autoflush=False, expire_on_commit=False
                )
    assert _engine is not None
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    if _session_factory is None:
        get_engine()
    assert _session_factory is not None
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _sqlite_default_sql(col) -> str:
    """Return a safe SQL literal default when adding NOT NULL columns to existing rows."""
    if col.default is not None and col.default.is_scalar:
        arg = col.default.arg
        if isinstance(arg, bool):
            return "1" if arg else "0"
        if isinstance(arg, (int, float)):
            return str(arg)
        if isinstance(arg, str):
            escaped = arg.replace("'", "''")
            return f"'{escaped}'"
    type_name = str(col.type).upper()
    if "BOOL" in type_name or "INT" in type_name:
        return "0"
    if "FLOAT" in type_name or "NUMERIC" in type_name or "REAL" in type_name:
        return "0.0"
    return "''"


def _needs_sqlite_table_rebuild(conn, table_name: str) -> bool:
    row = conn.execute(
        text("SELECT sql FROM sqlite_master WHERE type='table' AND name=:name"),
        {"name": table_name},
    ).fetchone()
    if not row or not row[0]:
        return False
    sql_text = str(row[0])
    if "__old_" in sql_text:
        return True
    if table_name == "matches" and (
        "IN ('T20', 'ODI', 'TEST')" in sql_text or "current_innings IN (1, 2)" in sql_text
    ):
        return True
    if table_name == "innings" and (
        "innings_number IN (1, 2)" in sql_text or "IN ('in_progress', 'completed')" in sql_text
    ):
        return True
    return False


def _sync_existing_schema() -> None:
    """Non-destructively add missing columns & relax legacy CHECK constraints on existing DBs."""
    engine = get_engine()
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    dialect = engine.dialect.name

    if dialect == "sqlite":
        with engine.begin() as conn:
            # First add any missing columns for tables that don't require a constraint rebuild
            for table in Base.metadata.sorted_tables:
                if table.name not in existing_tables:
                    continue
                if _needs_sqlite_table_rebuild(conn, table.name):
                    continue
                existing_cols = {c["name"] for c in inspect(conn).get_columns(table.name)}
                for col in table.columns:
                    if col.name in existing_cols:
                        continue
                    col_type = col.type.compile(dialect=engine.dialect)
                    if col.nullable:
                        ddl = f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col_type}'
                    else:
                        default_sql = _sqlite_default_sql(col)
                        ddl = (
                            f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" '
                            f"{col_type} NOT NULL DEFAULT {default_sql}"
                        )
                    conn.execute(text(ddl))
                    logger.info(
                        "Added missing SQLite column",
                        extra={"fields": {"table": table.name, "column": col.name}},
                    )

        # Rebuild tables whose legacy SQLite CHECK constraints block multi-innings/formats
        rebuild_tables = []
        with engine.connect() as conn:
            for table in Base.metadata.sorted_tables:
                if table.name in existing_tables and _needs_sqlite_table_rebuild(conn, table.name):
                    rebuild_tables.append(table)

        if rebuild_tables:
            with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                conn.execute(text("PRAGMA foreign_keys=OFF"))
                conn.execute(text("PRAGMA legacy_alter_table=ON"))
                try:
                    for table in rebuild_tables:
                        old_cols = {c["name"] for c in inspect(conn).get_columns(table.name)}
                        old_name = f"__old_{table.name}"
                        conn.execute(text(f'DROP TABLE IF EXISTS "{old_name}"'))
                        conn.execute(text(f'ALTER TABLE "{table.name}" RENAME TO "{old_name}"'))
                        # SQLite keeps index names bound to the renamed old table; drop them before recreating
                        for idx in table.indexes:
                            conn.execute(text(f'DROP INDEX IF EXISTS "{idx.name}"'))
                        # Create table with the exact new ORM schema (FKs, CHECKs, indexes)
                        table.create(bind=conn, checkfirst=False)

                        insert_cols: list[str] = []
                        select_exprs: list[str] = []
                        for col in table.columns:
                            insert_cols.append(f'"{col.name}"')
                            if col.name in old_cols:
                                select_exprs.append(f'"{col.name}"')
                            elif col.nullable:
                                select_exprs.append("NULL")
                            else:
                                select_exprs.append(_sqlite_default_sql(col))

                        cols_sql = ", ".join(insert_cols)
                        sel_sql = ", ".join(select_exprs)
                        conn.execute(
                            text(
                                f'INSERT INTO "{table.name}" ({cols_sql}) '
                                f'SELECT {sel_sql} FROM "{old_name}"'
                            )
                        )
                        conn.execute(text(f'DROP TABLE "{old_name}"'))
                        logger.info(
                            "Rebuilt SQLite table to apply multi-format constraints",
                            extra={"fields": {"table": table.name}},
                        )
                finally:
                    conn.execute(text("PRAGMA legacy_alter_table=OFF"))
                    conn.execute(text("PRAGMA foreign_keys=ON"))
                    conn.execute(text("PRAGMA foreign_keys=ON"))
    elif dialect == "postgresql":
        with engine.begin() as conn:
            for table in Base.metadata.sorted_tables:
                if table.name not in existing_tables:
                    continue
                existing_cols = {c["name"] for c in inspect(conn).get_columns(table.name)}
                for col in table.columns:
                    if col.name in existing_cols:
                        continue
                    col_type = col.type.compile(dialect=engine.dialect)
                    if col.nullable:
                        ddl = f'ALTER TABLE "{table.name}" ADD COLUMN IF NOT EXISTS "{col.name}" {col_type}'
                    else:
                        default_sql = _sqlite_default_sql(col)
                        if "BOOL" in col_type.upper():
                            default_sql = "TRUE" if default_sql == "1" else "FALSE"
                        ddl = (
                            f'ALTER TABLE "{table.name}" ADD COLUMN IF NOT EXISTS "{col.name}" '
                            f"{col_type} NOT NULL DEFAULT {default_sql}"
                        )
                    conn.execute(text(ddl))


def create_all_tables() -> None:
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=get_engine())
    _sync_existing_schema()
