"""Comprehensive cricket platform schema evolution (non-destructive).

Revision ID: 0003_comprehensive_cricket_platform
Revises: 0002_cricbuzz_rich_schema
Create Date: 2026-12-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_comprehensive_cricket_platform"
down_revision: str | None = "0002_cricbuzz_rich_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def _has_column(inspector: sa.Inspector, table: str, column: str) -> bool:
    return any(c["name"] == column for c in inspector.get_columns(table))


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.alter_column("alembic_version", "version_num", type_=sa.String(64))
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # --- New tables ---
    if "teams" not in existing_tables:
        op.create_table(
            "teams",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("name", sa.String(100), nullable=False, unique=True),
            sa.Column("short_name", sa.String(40), nullable=False),
            sa.Column("code", sa.String(10), nullable=False),
            sa.Column("color", sa.String(24), nullable=False, server_default="#00b88a"),
            sa.Column("category", sa.String(32), nullable=False, server_default="international"),
            sa.Column("region", sa.String(80), nullable=True),
            sa.Column("data_source", sa.String(24), nullable=False, server_default="demo_simulation"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_teams_category", "teams", ["category"])
        op.create_index("ix_teams_code", "teams", ["code"])

    if "competitions" not in existing_tables:
        op.create_table(
            "competitions",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("name", sa.String(160), nullable=False),
            sa.Column("short_name", sa.String(60), nullable=False),
            sa.Column("season", sa.String(24), nullable=False, server_default="2026"),
            sa.Column("format", sa.String(24), nullable=False, server_default="T20"),
            sa.Column("category", sa.String(32), nullable=False, server_default="international"),
            sa.Column("status", sa.String(24), nullable=False, server_default="ongoing"),
            sa.Column("data_source", sa.String(24), nullable=False, server_default="demo_simulation"),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("format_config", JSONType, nullable=True),
            sa.Column("playoff_structure", JSONType, nullable=True),
            sa.Column("start_date", sa.String(24), nullable=True),
            sa.Column("end_date", sa.String(24), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_competitions_category", "competitions", ["category"])
        op.create_index("ix_competitions_status", "competitions", ["status"])

    if "tournament_standings" not in existing_tables:
        op.create_table(
            "tournament_standings",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column(
                "competition_id",
                sa.String(64),
                sa.ForeignKey("competitions.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("group_name", sa.String(40), nullable=False, server_default="Table"),
            sa.Column("team_name", sa.String(100), nullable=False),
            sa.Column("played", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("won", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("lost", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("tied", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("drawn", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("no_result", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("points", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("net_run_rate", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("runs_for", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("overs_for", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("runs_against", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("overs_against", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("form_last5", JSONType, nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("competition_id", "team_name", name="uq_standings_comp_team"),
        )
        op.create_index("ix_standings_comp_group", "tournament_standings", ["competition_id", "group_name"])

    if "match_interruptions" not in existing_tables:
        op.create_table(
            "match_interruptions",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column(
                "match_id",
                sa.String(64),
                sa.ForeignKey("matches.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("interruption_type", sa.String(32), nullable=False),
            sa.Column("overs_lost", sa.Float(), nullable=True),
            sa.Column("revised_overs", sa.Integer(), nullable=True),
            sa.Column("revised_target", sa.Integer(), nullable=True),
            sa.Column("note", sa.String(280), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_interruptions_match", "match_interruptions", ["match_id", "created_at"])

    if "advanced_predictions" not in existing_tables:
        op.create_table(
            "advanced_predictions",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column(
                "user_id",
                sa.String(36),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "match_id",
                sa.String(64),
                sa.ForeignKey("matches.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("innings", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("market_type", sa.String(40), nullable=False),
            sa.Column("selection", sa.String(120), nullable=False),
            sa.Column("actual_outcome", sa.String(120), nullable=True),
            sa.Column("points", sa.Integer(), nullable=True),
            sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
            sa.Column("locked_at_seq", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint(
                "user_id",
                "match_id",
                "cycle",
                "market_type",
                "innings",
                name="uq_adv_pred_user_market",
            ),
        )
        op.create_index("ix_adv_pred_match_status", "advanced_predictions", ["match_id", "status"])

    if "user_preferences" not in existing_tables:
        op.create_table(
            "user_preferences",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column(
                "user_id",
                sa.String(36),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
                unique=True,
            ),
            sa.Column("favorite_teams", JSONType, nullable=False),
            sa.Column("favorite_players", JSONType, nullable=False),
            sa.Column("followed_matches", JSONType, nullable=False),
            sa.Column("match_reminders", JSONType, nullable=False),
            sa.Column("notify_wickets", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("notify_milestones", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("notify_toss", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("notify_match_start", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "provider_sync_states" not in existing_tables:
        op.create_table(
            "provider_sync_states",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("display_name", sa.String(120), nullable=False),
            sa.Column("mode", sa.String(24), nullable=False, server_default="demo_simulation"),
            sa.Column("status", sa.String(24), nullable=False, server_default="healthy"),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_error", sa.String(280), nullable=True),
            sa.Column("records_synced", sa.Integer(), nullable=False, server_default="0"),
        )

    # --- Extend existing tables non-destructively ---
    player_cols = [
        ("batting_style", sa.Column("batting_style", sa.String(48), nullable=True)),
        ("bowling_style", sa.Column("bowling_style", sa.String(64), nullable=True)),
        ("is_captain", sa.Column("is_captain", sa.Boolean(), nullable=False, server_default=sa.false())),
    ]
    for name, col in player_cols:
        if not _has_column(inspector, "players", name):
            op.add_column("players", col)

    match_cols = [
        ("competition_id", sa.Column("competition_id", sa.String(64), nullable=True)),
        ("match_number", sa.Column("match_number", sa.String(40), nullable=True)),
        ("match_date", sa.Column("match_date", sa.String(40), nullable=True)),
        ("category", sa.Column("category", sa.String(32), nullable=False, server_default="international")),
        ("data_source", sa.Column("data_source", sa.String(24), nullable=False, server_default="demo_simulation")),
        ("format_config", sa.Column("format_config", JSONType, nullable=True)),
        ("winner_team", sa.Column("winner_team", sa.String(80), nullable=True)),
        ("result_type", sa.Column("result_type", sa.String(32), nullable=True)),
        ("max_days", sa.Column("max_days", sa.Integer(), nullable=False, server_default="1")),
        ("current_day", sa.Column("current_day", sa.Integer(), nullable=False, server_default="1")),
        ("current_session", sa.Column("current_session", sa.Integer(), nullable=False, server_default="1")),
        ("follow_on_enforced", sa.Column("follow_on_enforced", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("dls_applied", sa.Column("dls_applied", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("revised_target", sa.Column("revised_target", sa.Integer(), nullable=True)),
        ("revised_overs", sa.Column("revised_overs", sa.Integer(), nullable=True)),
        ("super_over_count", sa.Column("super_over_count", sa.Integer(), nullable=False, server_default="0")),
        ("weather_note", sa.Column("weather_note", sa.String(200), nullable=True)),
    ]
    for name, col in match_cols:
        if not _has_column(inspector, "matches", name):
            op.add_column("matches", col)

    innings_cols = [
        ("innings_type", sa.Column("innings_type", sa.String(24), nullable=False, server_default="regular")),
        ("max_balls", sa.Column("max_balls", sa.Integer(), nullable=True)),
        ("is_declared", sa.Column("is_declared", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("is_forfeited", sa.Column("is_forfeited", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("is_follow_on", sa.Column("is_follow_on", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("is_free_hit_next", sa.Column("is_free_hit_next", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("day_number", sa.Column("day_number", sa.Integer(), nullable=True)),
        ("session_number", sa.Column("session_number", sa.Integer(), nullable=True)),
    ]
    for name, col in innings_cols:
        if not _has_column(inspector, "innings", name):
            op.add_column("innings", col)

    ball_cols = [
        ("penalty_runs", sa.Column("penalty_runs", sa.Integer(), nullable=False, server_default="0")),
        ("overthrows", sa.Column("overthrows", sa.Integer(), nullable=False, server_default="0")),
        ("is_dead_ball", sa.Column("is_dead_ball", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("is_free_hit", sa.Column("is_free_hit", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("bowler_credited", sa.Column("bowler_credited", sa.Boolean(), nullable=False, server_default=sa.true())),
        ("fielder_id", sa.Column("fielder_id", sa.String(64), nullable=True)),
        ("fielder_name", sa.Column("fielder_name", sa.String(100), nullable=True)),
        ("review_outcome", sa.Column("review_outcome", sa.String(24), nullable=True)),
        ("phase", sa.Column("phase", sa.String(32), nullable=True)),
        ("shot_zone", sa.Column("shot_zone", sa.String(32), nullable=True)),
        ("shot_angle", sa.Column("shot_angle", sa.Float(), nullable=True)),
        ("shot_distance", sa.Column("shot_distance", sa.Float(), nullable=True)),
        ("pitch_line", sa.Column("pitch_line", sa.String(32), nullable=True)),
        ("pitch_length", sa.Column("pitch_length", sa.String(32), nullable=True)),
    ]
    for name, col in ball_cols:
        if not _has_column(inspector, "balls", name):
            op.add_column("balls", col)

    # Relax PostgreSQL check constraints on matches/innings/balls to allow multi-innings & all formats
    if bind.dialect.name == "postgresql":
        for tbl, ck in [
            ("matches", "ck_matches_status"),
            ("matches", "ck_matches_format"),
            ("matches", "ck_matches_current_innings"),
            ("innings", "ck_innings_number"),
            ("innings", "ck_innings_wickets"),
            ("innings", "ck_innings_status"),
            ("balls", "ck_balls_event_tag"),
        ]:
            op.execute(f"ALTER TABLE {tbl} DROP CONSTRAINT IF EXISTS {ck}")
        op.create_check_constraint(
            "ck_matches_status",
            "matches",
            "status IN ('upcoming', 'live', 'completed', 'abandoned', 'no_result', 'drawn', 'innings_break')",
        )
        op.create_check_constraint("ck_matches_current_innings", "matches", "current_innings >= 1")
        op.create_check_constraint("ck_innings_number", "innings", "innings_number >= 1")
        op.create_check_constraint("ck_innings_wickets", "innings", "wickets >= 0 AND wickets <= 11")
        op.create_check_constraint(
            "ck_innings_status",
            "innings",
            "status IN ('in_progress', 'completed', 'declared', 'forfeited')",
        )


def downgrade() -> None:
    op.drop_table("provider_sync_states")
    op.drop_table("user_preferences")
    op.drop_table("advanced_predictions")
    op.drop_table("match_interruptions")
    op.drop_table("tournament_standings")
    op.drop_table("competitions")
    op.drop_table("teams")
