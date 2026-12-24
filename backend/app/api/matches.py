import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.db.session import get_db, session_scope
from app.models import AICommentary, InningsSummary, Match, MatchInterruption, Player, User
from app.schemas.contracts import (
    BallsListResponse,
    MatchesListResponse,
    MatchResponse,
    SimulateRequest,
    SimulateResponse,
)
from app.services.analytics import compute_match_analytics
from app.services.match_engine import compute_scorecard, get_balls_since, serialize_match
from app.services.scoring import DeliveryInput

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("", response_model=MatchesListResponse)
async def list_matches(request: Request) -> MatchesListResponse:
    infra = request.app.state.infra

    def _load_matches() -> list[Match]:
        with session_scope() as db:
            rows = db.scalars(select(Match).order_by(Match.created_at.asc())).all()
            for m in rows:
                db.expunge(m)
            return list(rows)

    matches = await asyncio.to_thread(_load_matches)
    out: list[MatchResponse] = []
    for m in matches:
        cached = await infra.get_cached_match_snapshot(m.id)
        if (
            cached is not None
            and cached.get("last_seq") == m.last_seq
            and cached.get("current_cycle") == m.current_cycle
            and cached.get("status") == m.status
        ):
            out.append(MatchResponse(**cached))
            continue

        def _serialize_one(match_id: str = m.id) -> dict:
            with session_scope() as db:
                row = db.get(Match, match_id)
                assert row is not None
                return serialize_match(db, row)

        data = await asyncio.to_thread(_serialize_one)
        await infra.cache_match_snapshot(m.id, data, ttl_seconds=30)
        out.append(MatchResponse(**data))
    return MatchesListResponse(matches=out)


@router.get("/{match_id}", response_model=MatchResponse)
async def get_match(match_id: str, request: Request) -> MatchResponse:
    infra = request.app.state.infra

    def _load_head() -> tuple[int, int, str] | None:
        with session_scope() as db:
            m = db.get(Match, match_id)
            return None if m is None else (m.last_seq, m.current_cycle, m.status)

    head = await asyncio.to_thread(_load_head)
    if head is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    last_seq, current_cycle, match_status = head
    cached = await infra.get_cached_match_snapshot(match_id)
    if (
        cached is not None
        and cached.get("last_seq") == last_seq
        and cached.get("current_cycle") == current_cycle
        and cached.get("status") == match_status
    ):
        return MatchResponse(**cached)

    def _serialize() -> dict:
        with session_scope() as db:
            m = db.get(Match, match_id)
            assert m is not None
            return serialize_match(db, m)

    data = await asyncio.to_thread(_serialize)
    await infra.cache_match_snapshot(match_id, data, ttl_seconds=30)
    return MatchResponse(**data)


@router.get("/{match_id}/players")
def get_match_players(match_id: str, db: Annotated[Session, Depends(get_db)]) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    players = db.scalars(
        select(Player)
        .where(Player.team.in_([match.team_a, match.team_b]))
        .order_by(Player.team.asc(), Player.jersey_number.asc())
    ).all()
    return {
        "match_id": match_id,
        "players": [
            {
                "id": p.id,
                "name": p.name,
                "short_name": p.short_name,
                "team": p.team,
                "role": p.role,
                "jersey_number": p.jersey_number,
                "avatar_url": p.avatar_url,
            }
            for p in players
        ],
    }


@router.get("/{match_id}/balls", response_model=BallsListResponse)
async def get_match_balls(
    match_id: str,
    request: Request,
    since: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=2000),
) -> BallsListResponse:
    def _get_head() -> int | None:
        with session_scope() as db:
            m = db.get(Match, match_id)
            return None if m is None else m.last_seq

    last_seq = await asyncio.to_thread(_get_head)
    if last_seq is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    # Cricbuzz hot-window pattern: try Valkey/Redis Stream RAM cache first
    hot = await request.app.state.infra.read_balls_since_hot(
        match_id, since, expected_last_seq=last_seq
    )
    if hot is not None:
        return BallsListResponse(balls=hot[:limit], last_seq=last_seq)  # type: ignore[arg-type]

    def _load_balls() -> list[dict]:
        with session_scope() as db:
            return get_balls_since(db, match_id, since, limit)

    balls = await asyncio.to_thread(_load_balls)
    return BallsListResponse(balls=balls, last_seq=last_seq)  # type: ignore[arg-type]


@router.get("/{match_id}/scorecard")
def get_scorecard(match_id: str, db: Annotated[Session, Depends(get_db)]) -> dict:
    try:
        return compute_scorecard(db, match_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{match_id}/analytics")
def get_analytics(match_id: str, db: Annotated[Session, Depends(get_db)]) -> dict:
    try:
        return compute_match_analytics(db, match_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{match_id}/interruptions")
def get_interruptions(match_id: str, db: Annotated[Session, Depends(get_db)]) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    rows = db.scalars(
        select(MatchInterruption)
        .where(MatchInterruption.match_id == match_id)
        .order_by(MatchInterruption.created_at.desc())
    ).all()
    return {
        "match_id": match_id,
        "interruptions": [
            {
                "id": r.id,
                "interruption_type": r.interruption_type,
                "overs_lost": r.overs_lost,
                "revised_overs": r.revised_overs,
                "revised_target": r.revised_target,
                "note": r.note,
                "is_active": r.is_active,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.get("/{match_id}/commentary")
def get_commentary(
    match_id: str,
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=30, ge=1, le=200),
) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    rows = db.scalars(
        select(AICommentary)
        .where(AICommentary.match_id == match_id)
        .order_by(AICommentary.ball_seq.desc())
        .limit(limit)
    ).all()
    summaries = db.scalars(
        select(InningsSummary)
        .where(InningsSummary.match_id == match_id)
        .order_by(InningsSummary.created_at.desc())
        .limit(4)
    ).all()
    return {
        "match_id": match_id,
        "commentary": [
            {
                "id": r.id,
                "ball_id": r.ball_id,
                "ball_seq": r.ball_seq,
                "commentary": r.commentary,
                "provider": r.provider,
                "timestamp": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "innings_summaries": [
            {
                "id": s.id,
                "cycle": s.cycle,
                "innings": s.innings_number,
                "batting_team": s.batting_team,
                "headline": s.headline,
                "highlights": s.highlights,
                "top_scorer_name": s.top_scorer_name,
                "top_scorer_runs": s.top_scorer_runs,
                "top_scorer_balls": s.top_scorer_balls,
                "top_bowler_name": s.top_bowler_name,
                "top_bowler_wickets": s.top_bowler_wickets,
                "top_bowler_runs": s.top_bowler_runs,
                "player_of_innings_name": s.player_of_innings_name,
                "hero_image_url": s.hero_image_url,
                "provider": s.provider,
                "timestamp": s.created_at.isoformat(),
            }
            for s in summaries
        ],
    }


@router.post("/{match_id}/simulate", response_model=SimulateResponse)
async def trigger_simulation(
    match_id: str,
    request: Request,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    payload: SimulateRequest | None = None,
) -> SimulateResponse:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    if match.id != request.app.state.settings.demo_match_id or match.status != "live":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only the active live match can be simulated.",
        )

    body = payload or SimulateRequest()
    override: DeliveryInput | None = None
    if (
        body.batter_runs is not None
        or body.extras is not None
        or body.extra_type is not None
        or body.wicket
    ):
        override = DeliveryInput(
            batter_runs=body.batter_runs or 0,
            extras=body.extras or 0,
            extra_type=body.extra_type,
            wicket=body.wicket,
            wicket_type=body.wicket_type or ("caught" if body.wicket else None),
        )
        try:
            override.validate()
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc

    simulator = request.app.state.simulator_for(match_id)
    generated = []
    for _ in range(body.count):
        ball_evt = await simulator.trigger_once(override=override)
        generated.append(ball_evt)
    return SimulateResponse(match_id=match_id, generated=len(generated), balls=generated)
