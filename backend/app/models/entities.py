import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('fan', 'admin')", name="ck_users_role"),
        Index("ix_users_email", "email"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="fan")
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (
        Index("ix_teams_category", "category"),
        Index("ix_teams_code", "code"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    short_name: Mapped[str] = mapped_column(String(40), nullable=False)
    code: Mapped[str] = mapped_column(String(10), nullable=False)
    color: Mapped[str] = mapped_column(String(24), nullable=False, default="#00b88a")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="international")
    region: Mapped[str | None] = mapped_column(String(80), nullable=True)
    data_source: Mapped[str] = mapped_column(String(24), nullable=False, default="demo_simulation")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class Competition(Base):
    __tablename__ = "competitions"
    __table_args__ = (
        Index("ix_competitions_category", "category"),
        Index("ix_competitions_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    short_name: Mapped[str] = mapped_column(String(60), nullable=False)
    season: Mapped[str] = mapped_column(String(24), nullable=False, default="2026")
    format: Mapped[str] = mapped_column(String(24), nullable=False, default="T20")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="international")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ongoing")
    data_source: Mapped[str] = mapped_column(String(24), nullable=False, default="demo_simulation")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    format_config: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    playoff_structure: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    start_date: Mapped[str | None] = mapped_column(String(24), nullable=True)
    end_date: Mapped[str | None] = mapped_column(String(24), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class TournamentStanding(Base):
    __tablename__ = "tournament_standings"
    __table_args__ = (
        UniqueConstraint("competition_id", "team_name", name="uq_standings_comp_team"),
        Index("ix_standings_comp_group", "competition_id", "group_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    competition_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False
    )
    group_name: Mapped[str] = mapped_column(String(40), nullable=False, default="Table")
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)
    played: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    won: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tied: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    drawn: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    no_result: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    net_run_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    runs_for: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    overs_for: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    runs_against: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    overs_against: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    form_last5: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (
        CheckConstraint(
            "role IN ('batter', 'bowler', 'all_rounder', 'wicket_keeper')",
            name="ck_players_role",
        ),
        UniqueConstraint("team", "name", name="uq_players_team_name"),
        Index("ix_players_team", "team"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    short_name: Mapped[str] = mapped_column(String(40), nullable=False)
    team: Mapped[str] = mapped_column(String(80), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False, default="batter")
    jersey_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    batting_style: Mapped[str | None] = mapped_column(String(48), nullable=True)
    bowling_style: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_captain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        CheckConstraint(
            "status IN ('upcoming', 'live', 'completed', 'abandoned', 'no_result', 'drawn', 'innings_break')",
            name="ck_matches_status",
        ),
        CheckConstraint(
            "toss_decision IS NULL OR toss_decision IN ('bat', 'bowl')",
            name="ck_matches_toss_decision",
        ),
        CheckConstraint("current_innings >= 1", name="ck_matches_current_innings"),
        CheckConstraint("current_cycle >= 1", name="ck_matches_current_cycle"),
        Index("ix_matches_status_format", "status", "format"),
        Index("ix_matches_competition", "competition_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    competition_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("competitions.id", ondelete="SET NULL"), nullable=True
    )
    series_name: Mapped[str] = mapped_column(
        String(160), nullable=False, default="Krikbuzz Premier Series 2026"
    )
    match_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    match_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    venue: Mapped[str] = mapped_column(
        String(160), nullable=False, default="Wankhede Stadium, Mumbai"
    )
    format: Mapped[str] = mapped_column(String(24), nullable=False, default="T20")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="international")
    data_source: Mapped[str] = mapped_column(String(24), nullable=False, default="demo_simulation")
    format_config: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    team_a: Mapped[str] = mapped_column(String(80), nullable=False)
    team_b: Mapped[str] = mapped_column(String(80), nullable=False)
    toss_winner: Mapped[str | None] = mapped_column(String(80), nullable=True)
    toss_decision: Mapped[str | None] = mapped_column(String(10), nullable=True)
    winner_team: Mapped[str | None] = mapped_column(String(80), nullable=True)
    result_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    result_text: Mapped[str | None] = mapped_column(String(240), nullable=True)
    player_of_match_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    player_of_match_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="upcoming")
    current_innings: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    overs_per_innings: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    max_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_day: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_session: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    follow_on_enforced: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dls_applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    revised_target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revised_overs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    super_over_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    weather_note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    innings_list: Mapped[list["Innings"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )


class Innings(Base):
    __tablename__ = "innings"
    __table_args__ = (
        UniqueConstraint("match_id", "cycle", "innings_number", name="uq_innings_match_cycle_num"),
        CheckConstraint("innings_number >= 1", name="ck_innings_number"),
        CheckConstraint("total_runs >= 0", name="ck_innings_total_runs"),
        CheckConstraint("wickets >= 0 AND wickets <= 11", name="ck_innings_wickets"),
        CheckConstraint("legal_balls >= 0", name="ck_innings_legal_balls"),
        CheckConstraint(
            "status IN ('in_progress', 'completed', 'declared', 'forfeited')",
            name="ck_innings_status",
        ),
        Index("ix_innings_match_cycle", "match_id", "cycle", "innings_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    innings_type: Mapped[str] = mapped_column(String(24), nullable=False, default="regular")
    batting_team: Mapped[str] = mapped_column(String(80), nullable=False)
    bowling_team: Mapped[str] = mapped_column(String(80), nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wickets: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    legal_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_balls: Mapped[int | None] = mapped_column(Integer, nullable=True)
    target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_declared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_forfeited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_follow_on: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_free_hit_next: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    day_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    session_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="in_progress")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    match: Mapped["Match"] = relationship(back_populates="innings_list")


class Ball(Base):
    __tablename__ = "balls"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
        CheckConstraint("seq >= 1", name="ck_balls_seq"),
        CheckConstraint("batter_runs >= 0", name="ck_balls_batter_runs"),
        CheckConstraint("extras >= 0", name="ck_balls_extras"),
        CheckConstraint("total_runs >= 0", name="ck_balls_total_runs"),
        CheckConstraint("over_number >= 1", name="ck_balls_over_number"),
        CheckConstraint("ball_number >= 1", name="ck_balls_ball_number"),
        Index("ix_balls_match_seq", "match_id", "seq"),
        Index(
            "ix_balls_match_cycle_innings_over",
            "match_id",
            "cycle",
            "innings_number",
            "over_number",
        ),
        Index("ix_balls_striker_id", "striker_id"),
        Index("ix_balls_bowler_id", "bowler_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    innings_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("innings.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batter_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extras: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    penalty_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    overthrows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extra_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_legal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_dead_ball: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_free_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wicket: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wicket_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    bowler_credited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fielder_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fielder_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    review_outcome: Mapped[str | None] = mapped_column(String(24), nullable=True)
    dismissed_batter_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    dismissed_batter: Mapped[str | None] = mapped_column(String(100), nullable=True)
    striker_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    striker: Mapped[str] = mapped_column(String(100), nullable=False)
    non_striker_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    non_striker: Mapped[str] = mapped_column(String(100), nullable=False)
    bowler_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    bowler: Mapped[str] = mapped_column(String(100), nullable=False)
    phase: Mapped[str | None] = mapped_column(String(32), nullable=True)
    shot_zone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    shot_angle: Mapped[float | None] = mapped_column(Float, nullable=True)
    shot_distance: Mapped[float | None] = mapped_column(Float, nullable=True)
    pitch_line: Mapped[str | None] = mapped_column(String(32), nullable=True)
    pitch_length: Mapped[str | None] = mapped_column(String(32), nullable=True)
    event_tag: Mapped[str] = mapped_column(String(24), nullable=False, default="normal")
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    score_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_wickets: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_legal_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    commentary_record: Mapped["AICommentary | None"] = relationship(
        back_populates="ball", uselist=False, cascade="all, delete-orphan"
    )


class MatchInterruption(Base):
    __tablename__ = "match_interruptions"
    __table_args__ = (Index("ix_interruptions_match", "match_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    interruption_type: Mapped[str] = mapped_column(String(32), nullable=False)
    overs_lost: Mapped[float | None] = mapped_column(Float, nullable=True)
    revised_overs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revised_target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str] = mapped_column(String(280), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "match_id", "cycle", "innings", "over_number", name="uq_prediction_user_over"
        ),
        CheckConstraint("bucket IN ('0-5', '6-10', '11+')", name="ck_predictions_bucket"),
        CheckConstraint(
            "actual_bucket IS NULL OR actual_bucket IN ('0-5', '6-10', '11+')",
            name="ck_predictions_actual_bucket",
        ),
        CheckConstraint("status IN ('pending', 'scored')", name="ck_predictions_status"),
        CheckConstraint("points IS NULL OR points IN (0, 3, 10)", name="ck_predictions_points"),
        Index("ix_predictions_leaderboard", "match_id", "status", "user_id"),
        Index("ix_predictions_settlement", "match_id", "cycle", "innings", "over_number", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    innings: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    bucket: Mapped[str] = mapped_column(String(10), nullable=False)
    actual_runs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_bucket: Mapped[str | None] = mapped_column(String(10), nullable=True)
    points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class AdvancedPrediction(Base):
    __tablename__ = "advanced_predictions"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "match_id",
            "cycle",
            "market_type",
            "innings",
            name="uq_adv_pred_user_market",
        ),
        Index("ix_adv_pred_match_status", "match_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    innings: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    market_type: Mapped[str] = mapped_column(String(40), nullable=False)
    selection: Mapped[str] = mapped_column(String(120), nullable=False)
    actual_outcome: Mapped[str | None] = mapped_column(String(120), nullable=True)
    points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    locked_at_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    favorite_teams: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    favorite_players: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    followed_matches: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    match_reminders: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    notify_wickets: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_milestones: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_toss: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notify_match_start: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class ProviderSyncState(Base):
    __tablename__ = "provider_sync_states"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="demo_simulation")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="healthy")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(280), nullable=True)
    records_synced: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint(
            "moderation_status IN ('approved', 'fallback_approved', 'blocked')",
            name="ck_chat_moderation_status",
        ),
        Index("ix_chat_match_created", "match_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    user_name: Mapped[str] = mapped_column(String(120), nullable=False)
    user_avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    moderation_status: Mapped[str] = mapped_column(String(24), nullable=False, default="approved")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class AICommentary(Base):
    __tablename__ = "ai_commentaries"
    __table_args__ = (
        UniqueConstraint("ball_id", name="uq_commentary_ball"),
        Index("ix_commentary_match_created", "match_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    ball_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("balls.id", ondelete="CASCADE"), nullable=False
    )
    ball_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    commentary: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="deterministic")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="generated")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    ball: Mapped["Ball"] = relationship(back_populates="commentary_record")


class InningsSummary(Base):
    __tablename__ = "innings_summaries"
    __table_args__ = (
        UniqueConstraint("match_id", "cycle", "innings_number", name="uq_innings_summary_key"),
        Index("ix_innings_summary_match", "match_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    cycle: Mapped[int] = mapped_column(Integer, nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batting_team: Mapped[str] = mapped_column(String(80), nullable=False)
    headline: Mapped[str] = mapped_column(String(240), nullable=False)
    highlights: Mapped[list] = mapped_column(JSONType, nullable=False)
    top_scorer_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    top_scorer_runs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    top_scorer_balls: Mapped[int | None] = mapped_column(Integer, nullable=True)
    top_bowler_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    top_bowler_wickets: Mapped[int | None] = mapped_column(Integer, nullable=True)
    top_bowler_runs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    player_of_innings_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    hero_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="deterministic")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (Index("ix_outbox_unpublished", "published_at", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
