"""Initial Krikbuzz Live schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-21
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(16), nullable=False, server_default="fan"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('fan', 'admin')", name="ck_users_role"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "matches",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("team_a", sa.String(80), nullable=False),
        sa.Column("team_b", sa.String(80), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="live"),
        sa.Column("current_innings", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("current_cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("overs_per_innings", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("last_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('upcoming', 'live', 'completed')", name="ck_matches_status"),
        sa.CheckConstraint("current_innings IN (1, 2)", name="ck_matches_current_innings"),
        sa.CheckConstraint("current_cycle >= 1", name="ck_matches_current_cycle"),
    )

    op.create_table(
        "innings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("match_id", sa.String(64), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("batting_team", sa.String(80), nullable=False),
        sa.Column("bowling_team", sa.String(80), nullable=False),
        sa.Column("total_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wickets", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("legal_balls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="in_progress"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("match_id", "cycle", "innings_number", name="uq_innings_match_cycle_num"),
        sa.CheckConstraint("innings_number IN (1, 2)", name="ck_innings_number"),
        sa.CheckConstraint("total_runs >= 0", name="ck_innings_total_runs"),
        sa.CheckConstraint("wickets >= 0 AND wickets <= 10", name="ck_innings_wickets"),
        sa.CheckConstraint("legal_balls >= 0", name="ck_innings_legal_balls"),
        sa.CheckConstraint("status IN ('in_progress', 'completed')", name="ck_innings_status"),
    )
    op.create_index("ix_innings_match_cycle", "innings", ["match_id", "cycle", "innings_number"])

    op.create_table(
        "balls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("match_id", sa.String(64), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("innings_id", sa.String(36), sa.ForeignKey("innings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("ball_number", sa.Integer(), nullable=False),
        sa.Column("batter_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extra_type", sa.String(20), nullable=True),
        sa.Column("is_legal", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("wicket", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("wicket_type", sa.String(40), nullable=True),
        sa.Column("dismissed_batter", sa.String(100), nullable=True),
        sa.Column("striker", sa.String(100), nullable=False),
        sa.Column("non_striker", sa.String(100), nullable=False),
        sa.Column("bowler", sa.String(100), nullable=False),
        sa.Column("score_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("score_wickets", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("score_legal_balls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("score_target", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
        sa.CheckConstraint("seq >= 1", name="ck_balls_seq"),
        sa.CheckConstraint("batter_runs >= 0", name="ck_balls_batter_runs"),
        sa.CheckConstraint("extras >= 0", name="ck_balls_extras"),
        sa.CheckConstraint("total_runs >= 0", name="ck_balls_total_runs"),
        sa.CheckConstraint("over_number >= 1", name="ck_balls_over_number"),
        sa.CheckConstraint("ball_number >= 1", name="ck_balls_ball_number"),
    )
    op.create_index("ix_balls_match_seq", "balls", ["match_id", "seq"])
    op.create_index(
        "ix_balls_match_cycle_innings_over",
        "balls",
        ["match_id", "cycle", "innings_number", "over_number"],
    )

    op.create_table(
        "predictions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("match_id", sa.String(64), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("innings", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("bucket", sa.String(10), nullable=False),
        sa.Column("actual_runs", sa.Integer(), nullable=True),
        sa.Column("actual_bucket", sa.String(10), nullable=True),
        sa.Column("points", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "user_id", "match_id", "cycle", "innings", "over_number", name="uq_prediction_user_over"
        ),
        sa.CheckConstraint("bucket IN ('0-5', '6-10', '11+')", name="ck_predictions_bucket"),
        sa.CheckConstraint(
            "actual_bucket IS NULL OR actual_bucket IN ('0-5', '6-10', '11+')",
            name="ck_predictions_actual_bucket",
        ),
        sa.CheckConstraint("status IN ('pending', 'scored')", name="ck_predictions_status"),
        sa.CheckConstraint("points IS NULL OR points IN (0, 3, 10)", name="ck_predictions_points"),
    )
    op.create_index("ix_predictions_leaderboard", "predictions", ["match_id", "status", "user_id"])
    op.create_index(
        "ix_predictions_settlement",
        "predictions",
        ["match_id", "cycle", "innings", "over_number", "status"],
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_name", sa.String(120), nullable=False),
        sa.Column("match_id", sa.String(64), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("moderation_status", sa.String(24), nullable=False, server_default="approved"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "moderation_status IN ('approved', 'fallback_approved', 'blocked')",
            name="ck_chat_moderation_status",
        ),
    )
    op.create_index("ix_chat_match_created", "chat_messages", ["match_id", "created_at"])

    op.create_table(
        "ai_commentaries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("match_id", sa.String(64), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ball_id", sa.String(36), sa.ForeignKey("balls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ball_seq", sa.Integer(), nullable=False),
        sa.Column("commentary", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False, server_default="deterministic"),
        sa.Column("status", sa.String(20), nullable=False, server_default="generated"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ball_id", name="uq_commentary_ball"),
    )
    op.create_index("ix_commentary_match_created", "ai_commentaries", ["match_id", "created_at"])

    op.create_table(
        "innings_summaries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("match_id", sa.String(64), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("batting_team", sa.String(80), nullable=False),
        sa.Column("headline", sa.String(240), nullable=False),
        sa.Column("highlights", JSON_TYPE, nullable=False),
        sa.Column("provider", sa.String(40), nullable=False, server_default="deterministic"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("match_id", "cycle", "innings_number", name="uq_innings_summary_key"),
    )
    op.create_index("ix_innings_summary_match", "innings_summaries", ["match_id", "created_at"])

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("aggregate_id", sa.String(64), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("payload", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_outbox_unpublished", "outbox_events", ["published_at", "created_at"])


def downgrade() -> None:
    op.drop_table("outbox_events")
    op.drop_table("innings_summaries")
    op.drop_table("ai_commentaries")
    op.drop_table("chat_messages")
    op.drop_table("predictions")
    op.drop_table("balls")
    op.drop_table("innings")
    op.drop_table("matches")
    op.drop_table("users")
