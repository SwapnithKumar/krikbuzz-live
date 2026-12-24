"""Safe read-only LLM Text-to-SQL executor for arbitrary cricket analytics queries.

Defense-in-depth security layers:
1. Strict schema prompt exposes ONLY public cricket tables (never users/secrets/chat/outbox/user_id).
2. Strict SQL validator enforces:
   - Single SELECT/WITH statement (no multi-statements, no comments, no RECURSIVE CTEs)
   - No write/DDL/admin/pragma/DoS keywords or functions
   - Strict table allowlist covering FROM, JOIN, AND comma-separated joins (strips quotes/backticks)
   - Blocks predictions.user_id to avoid enumerating personal prediction histories
   - Wraps outer query with `SELECT * FROM (...) AS _q LIMIT 50` (never rewrites subquery LIMITs)
3. Executes via true READ-ONLY connection:
   - PostgreSQL: `SET LOCAL TRANSACTION READ ONLY` + `SET LOCAL statement_timeout = '2500ms'`
   - SQLite (file-backed): `?mode=ro` URI + `PRAGMA query_only = ON` + `set_progress_handler` deadline
"""

from __future__ import annotations

import logging
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

ALLOWED_TABLES: frozenset[str] = frozenset(
    {
        "matches",
        "innings",
        "balls",
        "players",
        "predictions",
        "innings_summaries",
        "ai_commentaries",
    }
)

FORBIDDEN_IDENTIFIERS: frozenset[str] = frozenset(
    {
        "users",
        "user_preferences",
        "advanced_predictions",
        "provider_sync_states",
        "outbox_events",
        "chat_messages",
        "alembic_version",
        "password_hash",
        "user_id",
        "sqlite_master",
        "sqlite_schema",
        "sqlite_temp_master",
        "sqlite_temp_schema",
        "sqlite_stat1",
        "sqlite_stat2",
        "sqlite_stat3",
        "sqlite_stat4",
        "pg_catalog",
        "pg_user",
        "pg_roles",
        "pg_shadow",
        "pg_tables",
        "pg_settings",
        "pg_stat_activity",
        "information_schema",
    }
)

_FORBIDDEN_KEYWORDS_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|MERGE|GRANT|REVOKE|"
    r"ATTACH|DETACH|PRAGMA|PRAGMA_[A-Z0-9_]+|VACUUM|COPY|EXEC|EXECUTE|CALL|RECURSIVE|"
    r"INTO\s+OUTFILE|LOAD_EXTENSION|RANDOMBLOB|ZEROBLOB|PG_READ_FILE|PG_LS_DIR|"
    r"DBLINK|LO_EXPORT|CURRENT_SETTING|SET_CONFIG|SLEEP|PG_SLEEP|BENCHMARK)\b",
    re.IGNORECASE,
)

# Capture identifier tokens after FROM / JOIN / comma inside FROM clause
_FROM_SEGMENT_RE = re.compile(
    r"\bFROM\s+([^;]+?)(?=\bWHERE\b|\bGROUP\b|\bHAVING\b|\bORDER\b|\bLIMIT\b|\bUNION\b|\bEXCEPT\b|\bINTERSECT\b|\)|$)",
    re.IGNORECASE | re.DOTALL,
)
_JOIN_TARGET_RE = re.compile(r"\bJOIN\s+([`\"\[\]a-zA-Z0-9_.]+)", re.IGNORECASE)
_CTE_NAME_RE = re.compile(r"(?:\bWITH\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s*\(", re.IGNORECASE)
_STRING_LITERAL_RE = re.compile(r"'(?:''|[^'])*'")

PUBLIC_SCHEMA_DOC = """
Allowed read-only tables (DO NOT query any other table):
- matches(id, name, series_name, venue, format, team_a, team_b, toss_winner, toss_decision, result_text, player_of_match_name, status, current_innings, current_cycle, overs_per_innings, last_seq)
- innings(id, match_id, cycle, innings_number, batting_team, bowling_team, total_runs, wickets, legal_balls, target, status)
- balls(id, match_id, innings_id, seq, cycle, innings_number, over_number, ball_number, batter_runs, extras, total_runs, extra_type, is_legal, wicket, wicket_type, dismissed_batter, striker, non_striker, bowler, event_tag, score_runs, score_wickets, score_legal_balls, score_target)
- players(id, name, short_name, team, role, jersey_number)
- innings_summaries(match_id, cycle, innings_number, batting_team, headline, top_scorer_name, top_scorer_runs, top_scorer_balls, top_bowler_name, top_bowler_wickets, top_bowler_runs, player_of_innings_name)
- predictions(match_id, cycle, innings, over_number, bucket, actual_runs, actual_bucket, points, status) -- DO NOT select user_id
- ai_commentaries(match_id, ball_seq, commentary, provider)

Important cricket SQL rules:
- Use standard ANSI SQL compatible with BOTH SQLite and PostgreSQL (avoid ILIKE, STRING_AGG, FILTER WHERE, or dialect-specific date math).
- For current live match stats, filter balls by match_id = '{match_id}' AND cycle = (SELECT current_cycle FROM matches WHERE id = '{match_id}').
- For boolean columns (is_legal, wicket), use `CASE WHEN wicket THEN 1 ELSE 0 END` (works on BOTH SQLite and PostgreSQL).
- Legal ball count for overs = SUM(CASE WHEN is_legal THEN 1 ELSE 0 END).
- Bowler wickets exclude run_out: SUM(CASE WHEN wicket AND COALESCE(wicket_type,'') != 'run_out' THEN 1 ELSE 0 END).
- Byes and leg_byes are NOT charged to the bowler: SUM(CASE WHEN COALESCE(extra_type,'') NOT IN ('bye','leg_bye') THEN total_runs ELSE 0 END).
- Powerplay = over_number BETWEEN 1 AND 6; Middle = 7 AND 15; Death = 16 AND 20.
""".strip()


def _normalize_ident(raw: str) -> str:
    stripped = raw.strip().strip('`"[]')
    if "." in stripped:
        stripped = stripped.split(".")[-1].strip('`"[]')
    return stripped.lower()


def validate_safe_select_sql(sql: str) -> tuple[bool, str, str]:
    """Validate and wrap LLM-generated SQL. Returns (ok, safe_sql, error_reason)."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        return False, "", "Empty SQL query"

    # Strip string literals before structural keyword/table checks
    without_strings = _STRING_LITERAL_RE.sub("''", cleaned)

    if "--" in without_strings or "/*" in without_strings or "*/" in without_strings:
        return False, "", "SQL comments are disallowed"
    if ";" in without_strings:
        return False, "", "Multiple SQL statements are disallowed"

    first_token = without_strings.split(None, 1)[0].upper()
    if first_token not in {"SELECT", "WITH"}:
        return False, "", "Only read-only SELECT queries are allowed"

    if _FORBIDDEN_KEYWORDS_RE.search(without_strings):
        return False, "", "Query contains forbidden non-read-only keyword"

    lowered = without_strings.lower()
    for bad in FORBIDDEN_IDENTIFIERS:
        if re.search(rf"\b{re.escape(bad)}\b", lowered):
            return False, "", f"Access to restricted identifier '{bad}' is forbidden"

    cte_names = {m.group(1).lower() for m in _CTE_NAME_RE.finditer(without_strings)}

    # Check JOIN targets
    referenced: set[str] = set()
    for match in _JOIN_TARGET_RE.finditer(without_strings):
        referenced.add(_normalize_ident(match.group(1)))

    # Check FROM clause including comma-joins (e.g., `FROM matches m, balls b`)
    for seg_match in _FROM_SEGMENT_RE.finditer(without_strings):
        segment = seg_match.group(1)
        # Strip trailing JOIN portion inside the same FROM chunk
        head = re.split(r"\b(?:INNER|LEFT|RIGHT|FULL|CROSS|NATURAL)?\s*JOIN\b", segment, flags=re.IGNORECASE)[0]
        # Remove parenthesized subquery expressions while still validating any comma-joined tables
        depth = 0
        cleaned_chars: list[str] = []
        for ch in head:
            if ch == "(":
                depth += 1
            elif ch == ")" and depth > 0:
                depth -= 1
            elif depth == 0:
                cleaned_chars.append(ch)
        cleaned_head = "".join(cleaned_chars)
        for part in cleaned_head.split(","):
            token = part.strip().split(None, 1)
            if token:
                ident = _normalize_ident(token[0])
                # Skip alias keywords left over after removing a parenthesized subquery
                if ident in {"as", "lateral", "only"}:
                    continue
                referenced.add(ident)

    for tbl in referenced:
        if not tbl or tbl in cte_names:
            continue
        if tbl not in ALLOWED_TABLES:
            return False, "", f"Table '{tbl}' is not in the public allowlist"

    # Reject any wildcard column selection when predictions is queried (could leak user_id)
    if "predictions" in referenced and re.search(
        r"(?:\bSELECT\s+(?:DISTINCT\s+)?|,\s*)(?:[`\"\[\]a-zA-Z0-9_]+\s*\.\s*)?\*(?:\s*,|\s+FROM\b)",
        without_strings,
        re.IGNORECASE,
    ):
        return False, "", "Wildcard SELECT on predictions is disallowed"

    # Wrap outer query so LIMIT 50 always caps the final result without touching subqueries
    wrapped = f"SELECT * FROM ({cleaned}) AS _krikbuzz_q LIMIT 50"
    return True, wrapped, ""


def execute_readonly_sql(engine: Engine, safe_sql: str) -> list[dict[str, Any]]:
    """Execute a pre-validated SELECT query inside a true read-only context with timeout."""
    if engine.dialect.name == "sqlite" and engine.url.database and engine.url.database != ":memory:":
        db_path = Path(engine.url.database).resolve()
        ro_uri = f"file:{db_path}?mode=ro"
        raw_conn = sqlite3.connect(ro_uri, uri=True, timeout=2.0)
        try:
            raw_conn.execute("PRAGMA query_only = ON")
            deadline = time.monotonic() + 2.0

            def _abort_if_slow() -> int:
                return 1 if time.monotonic() > deadline else 0

            raw_conn.set_progress_handler(_abort_if_slow, 1000)
            cursor = raw_conn.execute(safe_sql)
            columns = [desc[0] for desc in (cursor.description or [])]
            rows = cursor.fetchmany(50)
            return [
                {
                    col: (
                        val
                        if isinstance(val, (int, float, str, bool)) or val is None
                        else str(val)
                    )
                    for col, val in zip(columns, row, strict=False)
                }
                for row in rows
            ]
        finally:
            raw_conn.close()

    with engine.connect() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("SET LOCAL TRANSACTION READ ONLY"))
            conn.execute(text("SET LOCAL statement_timeout = '2500ms'"))
        elif engine.dialect.name == "sqlite":
            conn.execute(text("PRAGMA query_only = ON"))
        result = conn.execute(text(safe_sql))
        columns = list(result.keys())
        rows = result.fetchmany(50)
        return [
            {
                col: (
                    val
                    if isinstance(val, (int, float, str, bool)) or val is None
                    else str(val)
                )
                for col, val in zip(columns, row, strict=False)
            }
            for row in rows
        ]
