from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- Health ---
class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


# --- Auth ---
class SignupRequest(BaseModel):
    # Extra fields (such as a client-supplied "role") are silently ignored so public signup
    # ALWAYS creates role="fan".
    model_config = ConfigDict(extra="ignore")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).lower().strip()

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be blank")
        return cleaned


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).lower().strip()


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    role: Literal["fan", "admin"]
    avatar_url: str | None = None


class AuthResponse(BaseModel):
    token: str
    user: UserResponse


# --- Matches & Balls ---
class ScoreSummary(BaseModel):
    runs: int
    wickets: int
    overs: str
    legal_balls: int
    run_rate: float
    target: int | None = None
    runs_required: int | None = None
    required_run_rate: float | None = None
    balls_remaining: int | None = None


class InningsScoreEntry(BaseModel):
    innings_number: int
    innings_type: str = "regular"
    batting_team: str
    bowling_team: str
    runs: int
    wickets: int
    overs: str
    legal_balls: int
    run_rate: float
    target: int | None = None
    is_declared: bool = False
    is_forfeited: bool = False
    is_follow_on: bool = False
    status: str


class PlayerResponse(BaseModel):
    id: str
    name: str
    short_name: str
    team: str
    role: str
    jersey_number: int | None = None
    avatar_url: str | None = None


class MatchResponse(BaseModel):
    id: str
    name: str
    competition_id: str | None = None
    series_name: str = "Krikbuzz Premier Series 2026"
    match_number: str | None = None
    match_date: str | None = None
    venue: str = "Wankhede Stadium, Mumbai"
    format: str = "T20"
    category: str = "international"
    data_source: str = "demo_simulation"
    balls_per_over: int = 6
    max_legal_balls: int | None = None
    max_days: int = 1
    current_day: int = 1
    current_session: int = 1
    follow_on_enforced: bool = False
    dls_applied: bool = False
    revised_target: int | None = None
    revised_overs: int | None = None
    super_over_count: int = 0
    weather_note: str | None = None
    lead_deficit_text: str | None = None
    format_config: dict | None = None
    team_a: str
    team_b: str
    toss_winner: str | None = None
    toss_decision: str | None = None
    winner_team: str | None = None
    result_type: str | None = None
    result_text: str | None = None
    player_of_match_id: str | None = None
    player_of_match_name: str | None = None
    batting_team: str
    bowling_team: str
    status: str
    current_innings: int
    current_cycle: int
    overs_per_innings: int
    current_over: int
    next_predictable_over: int
    last_seq: int
    score: ScoreSummary
    innings_scores: list[InningsScoreEntry] = []
    previous_over_summary: dict | None = None
    updated_at: datetime


class MatchesListResponse(BaseModel):
    matches: list[MatchResponse]


class BallEventResponse(BaseModel):
    type: Literal["ball"] = "ball"
    id: str
    seq: int
    match_id: str
    cycle: int
    innings: int
    over: int
    ball: int
    runs: int
    batter_runs: int
    extras: int
    extra_type: str | None = None
    total_runs: int
    is_legal: bool
    wicket: bool
    wicket_type: str | None = None
    dismissed_batter_id: str | None = None
    dismissed_batter: str | None = None
    striker_id: str | None = None
    striker: str
    non_striker_id: str | None = None
    non_striker: str
    bowler_id: str | None = None
    bowler: str
    event_tag: str = "normal"
    image_url: str | None = None
    commentary: str | None = None
    commentary_provider: str | None = None
    score: ScoreSummary
    timestamp: datetime


class BallsListResponse(BaseModel):
    balls: list[BallEventResponse]
    last_seq: int


# --- Predictions ---
class PredictionCreateRequest(BaseModel):
    innings: int = Field(ge=1, le=6)
    over: int = Field(ge=1, le=200)
    bucket: Literal["0-5", "6-10", "11+"]


class PredictionResponse(BaseModel):
    id: str
    user_id: str
    match_id: str
    cycle: int
    innings: int
    over: int
    bucket: str
    actual_runs: int | None = None
    actual_bucket: str | None = None
    points: int | None = None
    status: str
    created_at: datetime


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: str
    username: str
    total_points: int
    correct_predictions: int
    total_predictions: int
    accuracy_pct: float


class LeaderboardResponse(BaseModel):
    match_id: str
    leaderboard: list[LeaderboardEntry]


# --- Chat ---
class ChatCreateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message text cannot be empty")
        return cleaned


class ChatMessageResponse(BaseModel):
    type: Literal["chat"] = "chat"
    id: str
    match_id: str
    user_id: str
    user_name: str
    user_avatar_url: str | None = None
    text: str
    moderation_status: str
    timestamp: datetime


# --- Ask the Match ---
class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=300)
    language: Literal["en", "hi", "te", "ta", "kn"] = "en"

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty")
        return cleaned


class AskResponse(BaseModel):
    answer: str
    intent: str
    grounded: bool
    provider: str
    data_snapshot: dict | None = None
    generated_sql: str | None = None


# --- Simulation ---
class SimulateRequest(BaseModel):
    count: int = Field(default=1, ge=1, le=12)
    batter_runs: int | None = Field(default=None, ge=0, le=6)
    extras: int | None = Field(default=None, ge=0, le=6)
    extra_type: Literal["wide", "no_ball", "bye", "leg_bye"] | None = None
    wicket: bool = False
    wicket_type: str | None = None


class SimulateResponse(BaseModel):
    match_id: str
    generated: int
    balls: list[BallEventResponse]
