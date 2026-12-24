"""Fan prediction creation, locking enforcement, and personal history."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Ball, Match, Prediction
from app.services.formats import get_format_config
from app.services.match_engine import get_active_innings
from app.services.scoring import current_over_number


class PredictionError(Exception):
    def __init__(self, message: str, status_code: int = 409) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def create_prediction(
    db: Session,
    *,
    user_id: str,
    match_id: str,
    innings: int,
    over_number: int,
    bucket: str,
) -> Prediction:
    match_stmt = select(Match).where(Match.id == match_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        match_stmt = match_stmt.with_for_update()
    match = db.scalar(match_stmt)
    if match is None:
        raise PredictionError(f"Match '{match_id}' not found", status_code=404)
    if match.status == "completed":
        raise PredictionError("This match has completed; predictions are closed.", status_code=409)

    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    max_overs = (
        cfg.effective_max_legal_balls // cfg.balls_per_over
        if cfg.effective_max_legal_balls is not None
        else None
    )
    if over_number < 1 or (max_overs is not None and over_number > max_overs):
        raise PredictionError(
            f"Over must be between 1 and {max_overs}", status_code=422
        )

    cycle = match.current_cycle

    # Locking check 1: innings already passed
    if innings < match.current_innings:
        raise PredictionError(
            f"Innings {innings} has already completed; predictions are locked.", status_code=409
        )

    # Locking check 2: if predicting current innings, check if target over already started or finished
    if innings == match.current_innings:
        active_innings = get_active_innings(db, match)
        curr_over = current_over_number(active_innings.legal_balls, cfg.balls_per_over)
        if over_number < curr_over:
            raise PredictionError(
                f"Over {over_number} has already completed; predictions are locked.",
                status_code=409,
            )
        already_started = (
            db.scalar(
                select(func.count(Ball.id)).where(
                    Ball.match_id == match_id,
                    Ball.cycle == cycle,
                    Ball.innings_number == innings,
                    Ball.over_number == over_number,
                )
            )
            or 0
        ) > 0
        if already_started:
            raise PredictionError(
                f"Over {over_number} has already started; predictions are locked.", status_code=409
            )

    # Duplicate check before insert (backed by UNIQUE constraint for race safety)
    existing = db.scalar(
        select(Prediction).where(
            Prediction.user_id == user_id,
            Prediction.match_id == match_id,
            Prediction.cycle == cycle,
            Prediction.innings == innings,
            Prediction.over_number == over_number,
        )
    )
    if existing is not None:
        raise PredictionError(
            f"You have already submitted a prediction for innings {innings}, over {over_number}.",
            status_code=409,
        )

    prediction = Prediction(
        user_id=user_id,
        match_id=match_id,
        cycle=cycle,
        innings=innings,
        over_number=over_number,
        bucket=bucket,
        status="pending",
    )
    db.add(prediction)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise PredictionError(
            f"You have already submitted a prediction for innings {innings}, over {over_number}.",
            status_code=409,
        ) from exc
    db.refresh(prediction)
    return prediction


def list_user_predictions(db: Session, user_id: str, match_id: str) -> list[Prediction]:
    return list(
        db.scalars(
            select(Prediction)
            .where(Prediction.user_id == user_id, Prediction.match_id == match_id)
            .order_by(Prediction.created_at.desc())
            .limit(50)
        ).all()
    )
