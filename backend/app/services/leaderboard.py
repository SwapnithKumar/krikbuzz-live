"""Persistent prediction leaderboard aggregation."""

from __future__ import annotations

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Prediction, User


def compute_leaderboard(db: Session, match_id: str, limit: int = 50) -> list[dict]:
    rows = db.execute(
        select(
            User.id,
            User.name,
            func.coalesce(func.sum(Prediction.points), 0).label("total_points"),
            func.sum(case((Prediction.points == 10, 1), else_=0)).label("correct_predictions"),
            func.count(Prediction.id).label("total_predictions"),
        )
        .join(Prediction, Prediction.user_id == User.id)
        .where(Prediction.match_id == match_id, Prediction.status == "scored")
        .group_by(User.id, User.name)
        .order_by(
            func.coalesce(func.sum(Prediction.points), 0).desc(),
            func.sum(case((Prediction.points == 10, 1), else_=0)).desc(),
            func.count(Prediction.id).asc(),
            User.name.asc(),
        )
        .limit(limit)
    ).all()

    leaderboard: list[dict] = []
    for rank, row in enumerate(rows, start=1):
        total_preds = int(row.total_predictions or 0)
        correct_preds = int(row.correct_predictions or 0)
        accuracy = round((correct_preds / total_preds) * 100, 1) if total_preds > 0 else 0.0
        leaderboard.append(
            {
                "rank": rank,
                "user_id": row.id,
                "username": row.name,
                "total_points": int(row.total_points or 0),
                "correct_predictions": correct_preds,
                "total_predictions": total_preds,
                "accuracy_pct": accuracy,
            }
        )
    return leaderboard
