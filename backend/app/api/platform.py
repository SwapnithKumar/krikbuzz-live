"""Platform API routers: formats, tournaments, teams, players, providers, and user preferences."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models import Ball, Match, Player, Team, TournamentStanding, User, UserPreference
from app.services.formats import list_format_configs
from app.services.providers import provider_registry
from app.services.tournaments import get_competition_detail, list_competitions

router = APIRouter(prefix="/api", tags=["platform"])


# --- Formats ---
@router.get("/formats")
def get_formats() -> dict:
    return {"formats": list_format_configs()}


# --- Providers ---
@router.get("/providers/status")
def get_provider_statuses(db: Annotated[Session, Depends(get_db)]) -> dict:
    return {"providers": provider_registry.list_statuses(db)}


# --- Tournaments / Competitions ---
@router.get("/tournaments")
def get_tournaments(db: Annotated[Session, Depends(get_db)]) -> dict:
    return {"tournaments": list_competitions(db)}


@router.get("/tournaments/{competition_id}")
def get_tournament(competition_id: str, db: Annotated[Session, Depends(get_db)]) -> dict:
    detail = get_competition_detail(db, competition_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tournament not found")
    return detail


# --- Teams ---
@router.get("/teams")
def list_teams(db: Annotated[Session, Depends(get_db)]) -> dict:
    teams = db.scalars(select(Team).order_by(Team.category.asc(), Team.name.asc())).all()
    squad_counts = dict(
        db.execute(select(Player.team, func.count(Player.id)).group_by(Player.team)).all()
    )
    standings_agg = {
        row[0]: (int(row[1] or 0), int(row[2] or 0))
        for row in db.execute(
            select(
                TournamentStanding.team_name,
                func.coalesce(func.sum(TournamentStanding.played), 0),
                func.coalesce(func.sum(TournamentStanding.won), 0),
            ).group_by(TournamentStanding.team_name)
        ).all()
    }
    out = []
    for tm in teams:
        played, won = standings_agg.get(tm.name, (0, 0))
        out.append(
            {
                "id": tm.id,
                "name": tm.name,
                "short_name": tm.short_name,
                "code": tm.code,
                "color": tm.color,
                "category": tm.category,
                "region": tm.region,
                "data_source": tm.data_source,
                "squad_size": int(squad_counts.get(tm.name, 0)),
                "matches_played": played,
                "matches_won": won,
            }
        )
    return {"teams": out}


@router.get("/teams/{team_id}")
def get_team_profile(team_id: str, db: Annotated[Session, Depends(get_db)]) -> dict:
    tm = db.get(Team, team_id)
    if tm is None:
        # Allow lookup by exact name or code for convenience
        tm = db.scalar(
            select(Team).where(or_(Team.code == team_id.upper(), Team.name == team_id))
        )
    if tm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    players = db.scalars(
        select(Player).where(Player.team == tm.name).order_by(Player.jersey_number.asc())
    ).all()
    matches = db.scalars(
        select(Match)
        .where(or_(Match.team_a == tm.name, Match.team_b == tm.name))
        .order_by(Match.created_at.desc())
    ).all()
    standings = db.scalars(
        select(TournamentStanding).where(TournamentStanding.team_name == tm.name)
    ).all()

    # Head-to-head breakdown strictly from persisted matches
    h2h: dict[str, dict] = {}
    for m in matches:
        opp = m.team_b if m.team_a == tm.name else m.team_a
        rec = h2h.setdefault(opp, {"opponent": opp, "matches": 0, "wins": 0, "losses": 0})
        rec["matches"] += 1
        if m.winner_team == tm.name:
            rec["wins"] += 1
        elif m.winner_team == opp:
            rec["losses"] += 1

    return {
        "id": tm.id,
        "name": tm.name,
        "short_name": tm.short_name,
        "code": tm.code,
        "color": tm.color,
        "category": tm.category,
        "region": tm.region,
        "data_source": tm.data_source,
        "squad": [
            {
                "id": p.id,
                "name": p.name,
                "short_name": p.short_name,
                "role": p.role,
                "jersey_number": p.jersey_number,
                "batting_style": p.batting_style,
                "bowling_style": p.bowling_style,
                "is_captain": bool(getattr(p, "is_captain", False)),
            }
            for p in players
        ],
        "standings": [
            {
                "competition_id": s.competition_id,
                "played": s.played,
                "won": s.won,
                "lost": s.lost,
                "points": s.points,
                "net_run_rate": round(s.net_run_rate, 3),
                "form_last5": s.form_last5 or [],
            }
            for s in standings
        ],
        "matches": [
            {
                "id": m.id,
                "name": m.name,
                "format": m.format,
                "status": m.status,
                "venue": m.venue,
                "result_text": m.result_text,
                "data_source": m.data_source,
            }
            for m in matches
        ],
        "head_to_head": list(h2h.values()),
    }


# --- Players ---
@router.get("/players")
def list_players(
    db: Annotated[Session, Depends(get_db)],
    team: str | None = None,
    role: str | None = None,
) -> dict:
    stmt = select(Player).order_by(Player.team.asc(), Player.jersey_number.asc())
    if team:
        stmt = stmt.where(Player.team == team)
    if role:
        stmt = stmt.where(Player.role == role)
    rows = db.scalars(stmt).all()
    return {
        "players": [
            {
                "id": p.id,
                "name": p.name,
                "short_name": p.short_name,
                "team": p.team,
                "role": p.role,
                "jersey_number": p.jersey_number,
                "batting_style": p.batting_style,
                "bowling_style": p.bowling_style,
                "is_captain": bool(getattr(p, "is_captain", False)),
            }
            for p in rows
        ]
    }


@router.get("/players/{player_id}")
def get_player_profile(player_id: str, db: Annotated[Session, Depends(get_db)]) -> dict:
    p = db.get(Player, player_id)
    if p is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player not found")

    # Compute real format-wise statistics strictly from persisted ball ledger
    bat_balls = db.scalars(select(Ball).where(Ball.striker_id == p.id)).all()
    bowl_balls = db.scalars(select(Ball).where(Ball.bowler_id == p.id)).all()

    match_ids = {b.match_id for b in bat_balls} | {b.match_id for b in bowl_balls}
    matches_map = {}
    if match_ids:
        for m in db.scalars(select(Match).where(Match.id.in_(list(match_ids)))).all():
            matches_map[m.id] = m

    by_format: dict[str, dict] = {}

    def _bucket(fmt: str) -> dict:
        return by_format.setdefault(
            fmt,
            {
                "format": fmt,
                "matches": set(),
                "runs": 0,
                "balls_faced": 0,
                "fours": 0,
                "sixes": 0,
                "legal_balls_bowled": 0,
                "runs_conceded": 0,
                "wickets": 0,
            },
        )

    for b in bat_balls:
        m = matches_map.get(b.match_id)
        if not m:
            continue
        bk = _bucket(m.format)
        bk["matches"].add(m.id)
        bk["runs"] += b.batter_runs
        if b.extra_type != "wide" and not getattr(b, "is_dead_ball", False):
            bk["balls_faced"] += 1
        if b.batter_runs == 4:
            bk["fours"] += 1
        elif b.batter_runs == 6:
            bk["sixes"] += 1

    for b in bowl_balls:
        m = matches_map.get(b.match_id)
        if not m:
            continue
        bk = _bucket(m.format)
        bk["matches"].add(m.id)
        if b.is_legal:
            bk["legal_balls_bowled"] += 1
        if b.extra_type not in {"bye", "leg_bye", "penalty"}:
            bk["runs_conceded"] += b.total_runs
        if b.wicket and getattr(b, "bowler_credited", True) and b.wicket_type != "run_out":
            bk["wickets"] += 1

    format_stats = []
    total_runs = 0
    total_balls = 0
    total_wkts = 0
    total_bowl_balls = 0
    total_conceded = 0

    for bk in by_format.values():
        total_runs += bk["runs"]
        total_balls += bk["balls_faced"]
        total_wkts += bk["wickets"]
        total_bowl_balls += bk["legal_balls_bowled"]
        total_conceded += bk["runs_conceded"]
        format_stats.append(
            {
                "format": bk["format"],
                "matches": len(bk["matches"]),
                "runs": bk["runs"],
                "balls_faced": bk["balls_faced"],
                "strike_rate": round(bk["runs"] / bk["balls_faced"] * 100, 1)
                if bk["balls_faced"]
                else 0.0,
                "fours": bk["fours"],
                "sixes": bk["sixes"],
                "wickets": bk["wickets"],
                "overs_bowled": f"{bk['legal_balls_bowled'] // 6}.{bk['legal_balls_bowled'] % 6}",
                "economy": round(bk["runs_conceded"] / (bk["legal_balls_bowled"] / 6), 2)
                if bk["legal_balls_bowled"]
                else 0.0,
            }
        )

    recent_matches = [
        {
            "id": m.id,
            "name": m.name,
            "format": m.format,
            "status": m.status,
            "venue": m.venue,
            "data_source": m.data_source,
        }
        for m in matches_map.values()
    ]

    return {
        "id": p.id,
        "name": p.name,
        "short_name": p.short_name,
        "team": p.team,
        "role": p.role,
        "jersey_number": p.jersey_number,
        "batting_style": p.batting_style,
        "bowling_style": p.bowling_style,
        "is_captain": bool(getattr(p, "is_captain", False)),
        "data_note": "Statistics reflect persisted Krikbuzz Live match records (primarily demo simulations); external career histories are not fabricated.",
        "totals": {
            "matches": len(matches_map),
            "runs": total_runs,
            "balls_faced": total_balls,
            "strike_rate": round(total_runs / total_balls * 100, 1) if total_balls else 0.0,
            "wickets": total_wkts,
            "overs_bowled": f"{total_bowl_balls // 6}.{total_bowl_balls % 6}",
            "economy": round(total_conceded / (total_bowl_balls / 6), 2) if total_bowl_balls else 0.0,
        },
        "format_stats": format_stats,
        "recent_matches": recent_matches,
    }


# --- User Preferences & Personalization ---
class PreferencesUpdateRequest(BaseModel):
    favorite_teams: list[str] = Field(default_factory=list, max_length=20)
    favorite_players: list[str] = Field(default_factory=list, max_length=30)
    followed_matches: list[str] = Field(default_factory=list, max_length=30)
    match_reminders: list[str] = Field(default_factory=list, max_length=30)
    notify_wickets: bool = True
    notify_milestones: bool = True
    notify_toss: bool = False
    notify_match_start: bool = True


def _serialize_prefs(pref: UserPreference) -> dict:
    return {
        "favorite_teams": pref.favorite_teams or [],
        "favorite_players": pref.favorite_players or [],
        "followed_matches": pref.followed_matches or [],
        "match_reminders": pref.match_reminders or [],
        "notify_wickets": pref.notify_wickets,
        "notify_milestones": pref.notify_milestones,
        "notify_toss": pref.notify_toss,
        "notify_match_start": pref.notify_match_start,
    }


@router.get("/me/preferences")
def get_my_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    if pref is None:
        return {
            "favorite_teams": [],
            "favorite_players": [],
            "followed_matches": [],
            "match_reminders": [],
            "notify_wickets": True,
            "notify_milestones": True,
            "notify_toss": False,
            "notify_match_start": True,
        }
    return _serialize_prefs(pref)


@router.put("/me/preferences")
def update_my_preferences(
    payload: PreferencesUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    now = datetime.now(UTC)
    if pref is None:
        pref = UserPreference(
            user_id=current_user.id,
            favorite_teams=payload.favorite_teams,
            favorite_players=payload.favorite_players,
            followed_matches=payload.followed_matches,
            match_reminders=payload.match_reminders,
            notify_wickets=payload.notify_wickets,
            notify_milestones=payload.notify_milestones,
            notify_toss=payload.notify_toss,
            notify_match_start=payload.notify_match_start,
            updated_at=now,
        )
        db.add(pref)
    else:
        pref.favorite_teams = payload.favorite_teams
        pref.favorite_players = payload.favorite_players
        pref.followed_matches = payload.followed_matches
        pref.match_reminders = payload.match_reminders
        pref.notify_wickets = payload.notify_wickets
        pref.notify_milestones = payload.notify_milestones
        pref.notify_toss = payload.notify_toss
        pref.notify_match_start = payload.notify_match_start
        pref.updated_at = now
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        pref = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
        if pref is None:
            raise
        pref.favorite_teams = payload.favorite_teams
        pref.favorite_players = payload.favorite_players
        pref.followed_matches = payload.followed_matches
        pref.match_reminders = payload.match_reminders
        pref.notify_wickets = payload.notify_wickets
        pref.notify_milestones = payload.notify_milestones
        pref.notify_toss = payload.notify_toss
        pref.notify_match_start = payload.notify_match_start
        pref.updated_at = now
        db.commit()
    return _serialize_prefs(pref)
