"""Tournament standings, Net Run Rate (NRR), playoff brackets, and qualification scenarios."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Competition, Match, TournamentStanding


def calculate_nrr(
    runs_for: int, overs_for: float, runs_against: int, overs_against: float
) -> float:
    """Net Run Rate = (Runs For / Overs For) - (Runs Against / Overs Against)."""
    if overs_for <= 0 or overs_against <= 0:
        return 0.0
    return round((runs_for / overs_for) - (runs_against / overs_against), 3)


def list_competitions(db: Session) -> list[dict[str, Any]]:
    comps = db.scalars(select(Competition).order_by(Competition.created_at.asc())).all()
    results: list[dict[str, Any]] = []
    for c in comps:
        standings_rows = db.scalars(
            select(TournamentStanding)
            .where(TournamentStanding.competition_id == c.id)
            .order_by(TournamentStanding.points.desc(), TournamentStanding.net_run_rate.desc())
        ).all()
        match_count = len(
            db.scalars(select(Match.id).where(Match.competition_id == c.id)).all()
        )
        results.append(
            {
                "id": c.id,
                "name": c.name,
                "short_name": c.short_name,
                "season": c.season,
                "format": c.format,
                "category": c.category,
                "status": c.status,
                "data_source": c.data_source,
                "description": c.description,
                "start_date": c.start_date,
                "end_date": c.end_date,
                "match_count": match_count,
                "team_count": len(standings_rows),
                "leader": standings_rows[0].team_name if standings_rows else None,
            }
        )
    return results


def get_competition_detail(db: Session, competition_id: str) -> dict[str, Any] | None:
    comp = db.get(Competition, competition_id)
    if comp is None:
        return None
    standings_rows = db.scalars(
        select(TournamentStanding)
        .where(TournamentStanding.competition_id == comp.id)
        .order_by(
            TournamentStanding.group_name.asc(),
            TournamentStanding.points.desc(),
            TournamentStanding.net_run_rate.desc(),
            TournamentStanding.won.desc(),
        )
    ).all()

    standings = []
    top_cutoff = 4 if len(standings_rows) >= 4 else 2
    for idx, row in enumerate(standings_rows, start=1):
        qual_note = "In qualification spot" if idx <= top_cutoff else "Needs wins to climb"
        if row.played == 0:
            qual_note = "Yet to play"
        elif row.points >= 6 and len(standings_rows) >= 4:
            qual_note = "Strong qualification position"
        standings.append(
            {
                "position": idx,
                "group_name": row.group_name,
                "team_name": row.team_name,
                "played": row.played,
                "won": row.won,
                "lost": row.lost,
                "tied": row.tied,
                "drawn": row.drawn,
                "no_result": row.no_result,
                "points": row.points,
                "net_run_rate": round(row.net_run_rate, 3),
                "runs_for": row.runs_for,
                "overs_for": row.overs_for,
                "runs_against": row.runs_against,
                "overs_against": row.overs_against,
                "form_last5": row.form_last5 or [],
                "qualification_status": qual_note,
            }
        )

    matches = db.scalars(
        select(Match)
        .where(Match.competition_id == comp.id)
        .order_by(Match.created_at.asc())
    ).all()

    return {
        "id": comp.id,
        "name": comp.name,
        "short_name": comp.short_name,
        "season": comp.season,
        "format": comp.format,
        "category": comp.category,
        "status": comp.status,
        "data_source": comp.data_source,
        "description": comp.description,
        "format_config": comp.format_config,
        "playoff_structure": comp.playoff_structure or {},
        "start_date": comp.start_date,
        "end_date": comp.end_date,
        "standings": standings,
        "match_ids": [m.id for m in matches],
        "matches": [
            {
                "id": m.id,
                "name": m.name,
                "match_number": m.match_number,
                "venue": m.venue,
                "format": m.format,
                "team_a": m.team_a,
                "team_b": m.team_b,
                "status": m.status,
                "result_text": m.result_text,
                "data_source": m.data_source,
            }
            for m in matches
        ],
    }
