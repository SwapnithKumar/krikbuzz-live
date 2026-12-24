"""Add players table, rich match/ball/summary metadata, user avatars, and chat soft-delete.

Revision ID: 0002_cricbuzz_rich_schema
Revises: 0001_initial_schema
Create Date: 2026-12-21
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_cricbuzz_rich_schema"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "players",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("short_name", sa.String(40), nullable=False),
        sa.Column("team", sa.String(80), nullable=False),
        sa.Column("role", sa.String(24), nullable=False, server_default="batter"),
        sa.Column("jersey_number", sa.Integer(), nullable=True),
        sa.Column("avatar_url", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "role IN ('batter', 'bowler', 'all_rounder', 'wicket_keeper')",
            name="ck_players_role",
        ),
        sa.UniqueConstraint("team", "name", name="uq_players_team_name"),
    )
    op.create_index("ix_players_team", "players", ["team"])

    op.add_column("users", sa.Column("avatar_url", sa.String(500), nullable=True))

    op.add_column(
        "matches",
        sa.Column(
            "series_name",
            sa.String(160),
            nullable=False,
            server_default="Krikbuzz Premier Series 2026",
        ),
    )
    op.add_column(
        "matches",
        sa.Column(
            "venue",
            sa.String(160),
            nullable=False,
            server_default="Wankhede Stadium, Mumbai",
        ),
    )
    op.add_column("matches", sa.Column("format", sa.String(10), nullable=False, server_default="T20"))
    op.add_column("matches", sa.Column("toss_winner", sa.String(80), nullable=True))
    op.add_column("matches", sa.Column("toss_decision", sa.String(10), nullable=True))
    op.add_column("matches", sa.Column("result_text", sa.String(240), nullable=True))
    op.add_column("matches", sa.Column("player_of_match_id", sa.String(64), nullable=True))
    op.add_column("matches", sa.Column("player_of_match_name", sa.String(120), nullable=True))
    op.create_foreign_key(
        "fk_matches_player_of_match",
        "matches",
        "players",
        ["player_of_match_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint("ck_matches_format", "matches", "format IN ('T20', 'ODI', 'TEST')")
    op.create_check_constraint(
        "ck_matches_toss_decision",
        "matches",
        "toss_decision IS NULL OR toss_decision IN ('bat', 'bowl')",
    )

    op.add_column("balls", sa.Column("dismissed_batter_id", sa.String(64), nullable=True))
    op.add_column("balls", sa.Column("striker_id", sa.String(64), nullable=True))
    op.add_column("balls", sa.Column("non_striker_id", sa.String(64), nullable=True))
    op.add_column("balls", sa.Column("bowler_id", sa.String(64), nullable=True))
    op.add_column(
        "balls",
        sa.Column("event_tag", sa.String(20), nullable=False, server_default="normal"),
    )
    op.add_column("balls", sa.Column("image_url", sa.String(500), nullable=True))
    op.create_foreign_key(
        "fk_balls_dismissed_batter", "balls", "players", ["dismissed_batter_id"], ["id"], ondelete="SET NULL"
    )
    op.create_foreign_key(
        "fk_balls_striker", "balls", "players", ["striker_id"], ["id"], ondelete="SET NULL"
    )
    op.create_foreign_key(
        "fk_balls_non_striker", "balls", "players", ["non_striker_id"], ["id"], ondelete="SET NULL"
    )
    op.create_foreign_key(
        "fk_balls_bowler", "balls", "players", ["bowler_id"], ["id"], ondelete="SET NULL"
    )
    op.create_check_constraint(
        "ck_balls_event_tag",
        "balls",
        "event_tag IN ('normal', 'four', 'six', 'wicket', 'wide', 'no_ball', 'bye', 'leg_bye', 'milestone')",
    )

    op.add_column("chat_messages", sa.Column("user_avatar_url", sa.String(500), nullable=True))
    op.add_column("chat_messages", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("innings_summaries", sa.Column("top_scorer_name", sa.String(120), nullable=True))
    op.add_column("innings_summaries", sa.Column("top_scorer_runs", sa.Integer(), nullable=True))
    op.add_column("innings_summaries", sa.Column("top_scorer_balls", sa.Integer(), nullable=True))
    op.add_column("innings_summaries", sa.Column("top_bowler_name", sa.String(120), nullable=True))
    op.add_column("innings_summaries", sa.Column("top_bowler_wickets", sa.Integer(), nullable=True))
    op.add_column("innings_summaries", sa.Column("top_bowler_runs", sa.Integer(), nullable=True))
    op.add_column(
        "innings_summaries", sa.Column("player_of_innings_name", sa.String(120), nullable=True)
    )
    op.add_column("innings_summaries", sa.Column("hero_image_url", sa.String(500), nullable=True))


def downgrade() -> None:
    op.drop_column("innings_summaries", "hero_image_url")
    op.drop_column("innings_summaries", "player_of_innings_name")
    op.drop_column("innings_summaries", "top_bowler_runs")
    op.drop_column("innings_summaries", "top_bowler_wickets")
    op.drop_column("innings_summaries", "top_bowler_name")
    op.drop_column("innings_summaries", "top_scorer_balls")
    op.drop_column("innings_summaries", "top_scorer_runs")
    op.drop_column("innings_summaries", "top_scorer_name")

    op.drop_column("chat_messages", "deleted_at")
    op.drop_column("chat_messages", "user_avatar_url")

    op.drop_constraint("ck_balls_event_tag", "balls", type_="check")
    op.drop_constraint("fk_balls_bowler", "balls", type_="foreignkey")
    op.drop_constraint("fk_balls_non_striker", "balls", type_="foreignkey")
    op.drop_constraint("fk_balls_striker", "balls", type_="foreignkey")
    op.drop_constraint("fk_balls_dismissed_batter", "balls", type_="foreignkey")
    op.drop_column("balls", "image_url")
    op.drop_column("balls", "event_tag")
    op.drop_column("balls", "bowler_id")
    op.drop_column("balls", "non_striker_id")
    op.drop_column("balls", "striker_id")
    op.drop_column("balls", "dismissed_batter_id")

    op.drop_constraint("ck_matches_toss_decision", "matches", type_="check")
    op.drop_constraint("ck_matches_format", "matches", type_="check")
    op.drop_constraint("fk_matches_player_of_match", "matches", type_="foreignkey")
    op.drop_column("matches", "player_of_match_name")
    op.drop_column("matches", "player_of_match_id")
    op.drop_column("matches", "result_text")
    op.drop_column("matches", "toss_decision")
    op.drop_column("matches", "toss_winner")
    op.drop_column("matches", "format")
    op.drop_column("matches", "venue")
    op.drop_column("matches", "series_name")

    op.drop_column("users", "avatar_url")
    op.drop_table("players")
