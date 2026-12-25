from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models import AdvancedPrediction, Match, Prediction, User
from app.schemas.contracts import (
    LeaderboardResponse,
    PredictionCreateRequest,
    PredictionResponse,
)
from app.services.leaderboard import compute_leaderboard
from app.services.prediction import PredictionError, create_prediction, list_user_predictions
from app.services.rosters import get_roster

router = APIRouter(prefix="/api/matches", tags=["predictions"])


class MarketPredictionRequest(BaseModel):
    market_type: str = Field(
        pattern="^(match_winner|next_wicket|next_boundary|score_range|top_scorer)$"
    )
    selection: str = Field(min_length=1, max_length=120)
    innings: int | None = Field(default=None, ge=1, le=6)


def _build_prediction_markets(match: Match) -> list[dict]:
    roster_a = get_roster(match.team_a)["batters"][:5]
    roster_b = get_roster(match.team_b)["batters"][:5]
    is_t20_like = match.format in {"T20", "T20_FRANCHISE", "WOMENS_T20", "YOUTH_T20"}
    return [
        {
            "market_type": "match_winner",
            "title": "Match Winner",
            "points": 20,
            "locked": match.status in {"completed", "abandoned", "no_result"},
            "options": [match.team_a, match.team_b, "Tie / Draw"],
        },
        {
            "market_type": "next_wicket",
            "title": "Next Wicket Within 2 Overs?",
            "points": 15,
            "locked": match.status != "live",
            "options": ["Yes (≤ 2 overs)", "No (> 2 overs)"],
        },
        {
            "market_type": "next_boundary",
            "title": "Next Boundary Type",
            "points": 10,
            "locked": match.status != "live",
            "options": ["FOUR (4)", "SIX (6)"],
        },
        {
            "market_type": "score_range",
            "title": "Final Innings Score Range",
            "points": 25,
            "locked": match.status in {"completed", "abandoned"},
            "options": ["Under 150", "150–179", "180–209", "210+"]
            if is_t20_like
            else ["Under 220", "220–279", "280–339", "340+"],
        },
        {
            "market_type": "top_scorer",
            "title": "Top Scorer Pick",
            "points": 30,
            "locked": match.status in {"completed", "abandoned"},
            "options": roster_a + roster_b,
        },
    ]


@router.get("/{match_id}/predictions/markets")
def list_prediction_markets(
    match_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    markets = _build_prediction_markets(match)
    return {
        "match_id": match_id,
        "disclaimer": "Free fan engagement only — no real-money wagering.",
        "markets": markets,
    }


@router.get("/{match_id}/predictions/markets/me")
def get_my_market_predictions(
    match_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    rows = db.scalars(
        select(AdvancedPrediction)
        .where(
            AdvancedPrediction.user_id == current_user.id,
            AdvancedPrediction.match_id == match_id,
            AdvancedPrediction.cycle == match.current_cycle,
        )
        .order_by(AdvancedPrediction.created_at.desc())
        .limit(30)
    ).all()
    return {
        "match_id": match_id,
        "predictions": [
            {
                "id": r.id,
                "market_type": r.market_type,
                "selection": r.selection,
                "innings": r.innings,
                "status": r.status,
                "points": r.points,
                "actual_outcome": r.actual_outcome,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.post("/{match_id}/predictions/markets", status_code=status.HTTP_201_CREATED)
def submit_market_prediction(
    match_id: str,
    payload: MarketPredictionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    if match.status in {"completed", "abandoned", "no_result"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Predictions are locked for completed matches.",
        )
    innings = payload.innings if payload.innings is not None else match.current_innings
    if innings < match.current_innings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Innings {innings} is already completed.",
        )
    selection = payload.selection.strip()
    if not selection:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Selection cannot be empty.",
        )
    markets_by_type = {m["market_type"]: m for m in _build_prediction_markets(match)}
    market = markets_by_type.get(payload.market_type)
    if market is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported market type '{payload.market_type}'.",
        )
    if market["locked"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Market '{payload.market_type}' is currently locked.",
        )
    if selection not in market["options"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid selection '{selection}' for market '{payload.market_type}'.",
        )
    row = AdvancedPrediction(
        user_id=current_user.id,
        match_id=match_id,
        cycle=match.current_cycle,
        innings=innings,
        market_type=payload.market_type,
        selection=selection,
        status="pending",
        locked_at_seq=match.last_seq,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already submitted a prediction for '{payload.market_type}'.",
        ) from exc
    db.refresh(row)
    return {
        "id": row.id,
        "market_type": row.market_type,
        "selection": row.selection,
        "innings": row.innings,
        "status": row.status,
        "created_at": row.created_at.isoformat(),
    }


def _serialize_prediction(p: Prediction) -> PredictionResponse:
    return PredictionResponse(
        id=p.id,
        user_id=p.user_id,
        match_id=p.match_id,
        cycle=p.cycle,
        innings=p.innings,
        over=p.over_number,
        bucket=p.bucket,
        actual_runs=p.actual_runs,
        actual_bucket=p.actual_bucket,
        points=p.points,
        status=p.status,
        created_at=p.created_at,
    )


@router.post(
    "/{match_id}/predictions",
    response_model=PredictionResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_prediction(
    match_id: str,
    payload: PredictionCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PredictionResponse:
    try:
        pred = create_prediction(
            db,
            user_id=current_user.id,
            match_id=match_id,
            innings=payload.innings,
            over_number=payload.over,
            bucket=payload.bucket,
        )
    except PredictionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _serialize_prediction(pred)


@router.get("/{match_id}/predictions/me")
def get_my_predictions(
    match_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    from sqlalchemy import case, func, select

    preds = list_user_predictions(db, current_user.id, match_id)
    totals = db.execute(
        select(
            func.coalesce(func.sum(Prediction.points), 0),
            func.coalesce(func.sum(case((Prediction.points == 10, 1), else_=0)), 0),
        ).where(
            Prediction.user_id == current_user.id,
            Prediction.match_id == match_id,
            Prediction.status == "scored",
        )
    ).one()
    total_points = int(totals[0] or 0)
    exact_hits = int(totals[1] or 0)
    return {
        "match_id": match_id,
        "total_points": total_points,
        "exact_hits": exact_hits,
        "predictions": [_serialize_prediction(p).model_dump(mode="json") for p in preds],
    }


@router.get("/{match_id}/leaderboard", response_model=LeaderboardResponse)
def get_leaderboard(match_id: str, db: Annotated[Session, Depends(get_db)]) -> LeaderboardResponse:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    entries = compute_leaderboard(db, match_id)
    return LeaderboardResponse(match_id=match_id, leaderboard=entries)  # type: ignore[arg-type]
