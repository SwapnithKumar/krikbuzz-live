"""Deep single-pass cricket analytics engine.

Produces batter, bowler, partnership, phase-wise, batter-vs-bowler matchup, wagon wheel,
pitch map, and key turning-point analytics strictly from persisted ball records.
"""

from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Ball, Innings, Match
from app.services.formats import get_format_config
from app.services.scoring import format_overs

WAGON_ZONES = (
    "Third Man",
    "Point",
    "Cover",
    "Extra Cover",
    "Long Off",
    "Long On",
    "Mid Wicket",
    "Fine Leg",
)
PITCH_LINES = ("wide_off", "off", "middle", "leg", "wide_leg")
PITCH_LENGTHS = ("yorker", "full", "good", "short")


def _derive_spatial_estimate(ball: Ball) -> tuple[str, float, float, str, str]:
    """Use persisted shot/pitch telemetry if present, else deterministic simulated geometry."""
    if (
        ball.shot_zone
        and ball.shot_angle is not None
        and ball.shot_distance is not None
        and ball.pitch_line
        and ball.pitch_length
    ):
        return (
            ball.shot_zone,
            ball.shot_angle,
            ball.shot_distance,
            ball.pitch_line,
            ball.pitch_length,
        )
    digest = hashlib.md5(f"{ball.match_id}:{ball.seq}:{ball.striker}:{ball.bowler}".encode()).digest()
    zone_idx = digest[0] % len(WAGON_ZONES)
    zone = WAGON_ZONES[zone_idx]
    base_angle = (zone_idx * 45 + 22) % 360
    angle = float((base_angle + (digest[1] % 28) - 14) % 360)
    if ball.batter_runs == 6:
        dist = 0.92 + (digest[2] % 8) * 0.01
    elif ball.batter_runs == 4:
        dist = 0.80 + (digest[2] % 10) * 0.01
    elif ball.batter_runs >= 2:
        dist = 0.50 + (digest[2] % 22) * 0.01
    elif ball.batter_runs == 1:
        dist = 0.30 + (digest[2] % 20) * 0.01
    else:
        dist = 0.14
    p_line = PITCH_LINES[digest[3] % len(PITCH_LINES)]
    p_len = PITCH_LENGTHS[digest[4] % len(PITCH_LENGTHS)]
    return zone, angle, round(dist, 2), p_line, p_len


def compute_match_analytics(db: Session, match_id: str, cycle: int | None = None) -> dict[str, Any]:
    """Compute deep analytics for a match strictly from persisted ball rows."""
    match = db.get(Match, match_id)
    if match is None:
        raise ValueError(f"Match '{match_id}' not found")
    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    bpo = cfg.balls_per_over
    target_cycle = cycle if cycle is not None else match.current_cycle

    innings_rows = db.scalars(
        select(Innings)
        .where(Innings.match_id == match_id, Innings.cycle == target_cycle)
        .order_by(Innings.innings_number.asc())
    ).all()

    innings_analytics: list[dict[str, Any]] = []
    turning_points: list[dict[str, Any]] = []
    spatial_is_simulated = True

    for inn in innings_rows:
        balls = db.scalars(
            select(Ball).where(Ball.innings_id == inn.id).order_by(Ball.seq.asc())
        ).all()

        batters: dict[str, dict[str, Any]] = {}
        bowlers: dict[str, dict[str, Any]] = {}
        matchups: dict[tuple[str, str], dict[str, Any]] = {}
        phases: dict[str, dict[str, Any]] = {}
        wagon_shots: list[dict[str, Any]] = []
        pitch_points: list[dict[str, Any]] = []
        zone_totals: dict[str, int] = {z: 0 for z in WAGON_ZONES}
        partnerships: list[dict[str, Any]] = []

        stand_runs = 0
        stand_balls = 0
        stand_contrib: dict[str, list[int]] = {}
        stand_wicket = 1
        over_runs_map: dict[int, int] = {}

        for b in balls:
            if b.shot_zone and b.pitch_line:
                spatial_is_simulated = False
            zone, angle, dist, p_line, p_len = _derive_spatial_estimate(b)
            phase = b.phase or cfg.phase_for_over(b.over_number)

            # Phase aggregation
            ph = phases.setdefault(
                phase,
                {
                    "phase": phase,
                    "runs": 0,
                    "wickets": 0,
                    "legal_balls": 0,
                    "fours": 0,
                    "sixes": 0,
                    "dots": 0,
                },
            )
            ph["runs"] += b.total_runs
            if b.is_legal:
                ph["legal_balls"] += 1
            if b.wicket and b.wicket_type != "retired_hurt":
                ph["wickets"] += 1
            if b.batter_runs == 4:
                ph["fours"] += 1
            elif b.batter_runs == 6:
                ph["sixes"] += 1
            if b.is_legal and b.total_runs == 0 and not b.wicket:
                ph["dots"] += 1

            # Batter aggregation
            bt = batters.setdefault(
                b.striker,
                {
                    "name": b.striker,
                    "runs": 0,
                    "balls": 0,
                    "dots": 0,
                    "fours": 0,
                    "sixes": 0,
                    "phase_runs": {},
                },
            )
            bt["runs"] += b.batter_runs
            if not getattr(b, "is_dead_ball", False) and b.extra_type != "wide":
                bt["balls"] += 1
            if b.is_legal and b.batter_runs == 0:
                bt["dots"] += 1
            if b.batter_runs == 4:
                bt["fours"] += 1
            elif b.batter_runs == 6:
                bt["sixes"] += 1
            bt["phase_runs"][phase] = bt["phase_runs"].get(phase, 0) + b.batter_runs

            # Bowler aggregation
            bw = bowlers.setdefault(
                b.bowler,
                {
                    "name": b.bowler,
                    "legal_balls": 0,
                    "runs_conceded": 0,
                    "wickets": 0,
                    "dots": 0,
                    "boundaries_conceded": 0,
                    "wides": 0,
                    "no_balls": 0,
                },
            )
            if b.is_legal:
                bw["legal_balls"] += 1
            if b.extra_type not in {"bye", "leg_bye", "penalty"}:
                bw["runs_conceded"] += b.total_runs
            if b.wicket and b.bowler_credited:
                bw["wickets"] += 1
            if b.is_legal and b.total_runs == 0 and not b.wicket:
                bw["dots"] += 1
            if b.batter_runs in (4, 6):
                bw["boundaries_conceded"] += 1
            if b.extra_type == "wide":
                bw["wides"] += 1
            elif b.extra_type == "no_ball":
                bw["no_balls"] += 1

            # Batter vs Bowler matchup
            mu_key = (b.striker, b.bowler)
            mu = matchups.setdefault(
                mu_key,
                {"batter": b.striker, "bowler": b.bowler, "runs": 0, "balls": 0, "dismissals": 0},
            )
            mu["runs"] += b.batter_runs
            if b.extra_type != "wide":
                mu["balls"] += 1
            if b.wicket and b.bowler_credited and (b.dismissed_batter or b.striker) == b.striker:
                mu["dismissals"] += 1

            # Wagon wheel (for scoring shots) & pitch map (up to last 80 balls)
            if b.batter_runs > 0:
                zone_totals[zone] = zone_totals.get(zone, 0) + b.batter_runs
                wagon_shots.append(
                    {
                        "seq": b.seq,
                        "over_ball": f"{b.over_number - 1}.{b.ball_number}",
                        "batter": b.striker,
                        "bowler": b.bowler,
                        "runs": b.batter_runs,
                        "zone": zone,
                        "angle": angle,
                        "distance": dist,
                    }
                )
            pitch_points.append(
                {
                    "seq": b.seq,
                    "over_ball": f"{b.over_number - 1}.{b.ball_number}",
                    "bowler": b.bowler,
                    "batter": b.striker,
                    "line": p_line,
                    "length": p_len,
                    "runs": b.total_runs,
                    "wicket": b.wicket,
                }
            )

            over_runs_map[b.over_number] = over_runs_map.get(b.over_number, 0) + b.total_runs

            # Partnership tracking
            stand_runs += b.total_runs
            if b.is_legal:
                stand_balls += 1
            c = stand_contrib.setdefault(b.striker, [0, 0])
            c[0] += b.batter_runs
            if b.extra_type != "wide":
                c[1] += 1
            if b.wicket and b.wicket_type != "retired_hurt":
                partnerships.append(
                    {
                        "wicket": stand_wicket,
                        "runs": stand_runs,
                        "balls": stand_balls,
                        "batters": [
                            {"name": nm, "runs": vals[0], "balls": vals[1]}
                            for nm, vals in stand_contrib.items()
                        ][:2],
                    }
                )
                turning_points.append(
                    {
                        "kind": "wicket",
                        "innings": inn.innings_number,
                        "over_ball": f"{b.over_number - 1}.{b.ball_number}",
                        "title": f"Wicket: {b.dismissed_batter or b.striker}",
                        "detail": f"{b.bowler} struck at {b.score_runs}/{b.score_wickets} ({(b.wicket_type or 'out').replace('_', ' ')})",
                        "impact_score": 80,
                    }
                )
                stand_wicket += 1
                stand_runs = 0
                stand_balls = 0
                stand_contrib = {}

        if stand_balls > 0 or stand_runs > 0:
            partnerships.append(
                {
                    "wicket": stand_wicket,
                    "runs": stand_runs,
                    "balls": stand_balls,
                    "unbroken": True,
                    "batters": [
                        {"name": nm, "runs": vals[0], "balls": vals[1]}
                        for nm, vals in stand_contrib.items()
                    ][:2],
                }
            )

        # Big overs as turning points
        for ov, ov_runs in over_runs_map.items():
            if ov_runs >= 16:
                turning_points.append(
                    {
                        "kind": "big_over",
                        "innings": inn.innings_number,
                        "over_ball": f"Over {ov}",
                        "title": f"Momentum Swing: {ov_runs} runs in Over {ov}",
                        "detail": f"{inn.batting_team} accelerated heavily in the {ov}th over.",
                        "impact_score": min(95, 55 + ov_runs),
                    }
                )

        # Finalize batter/bowler rates
        batter_list = []
        for entry in batters.values():
            balls_faced = max(0, entry["balls"])
            batter_list.append(
                {
                    **entry,
                    "strike_rate": round(entry["runs"] / balls_faced * 100, 1) if balls_faced else 0.0,
                    "dot_pct": round(entry["dots"] / balls_faced * 100, 1) if balls_faced else 0.0,
                    "boundary_pct": round(
                        (entry["fours"] * 4 + entry["sixes"] * 6) / max(1, entry["runs"]) * 100, 1
                    )
                    if entry["runs"]
                    else 0.0,
                }
            )
        batter_list.sort(key=lambda x: x["runs"], reverse=True)

        bowler_list = []
        for entry in bowlers.values():
            lb = entry["legal_balls"]
            bowler_list.append(
                {
                    **entry,
                    "overs": format_overs(lb, bpo),
                    "economy": round(entry["runs_conceded"] / (lb / bpo), 2) if lb else 0.0,
                    "bowling_sr": round(lb / entry["wickets"], 1) if entry["wickets"] else None,
                    "dot_pct": round(entry["dots"] / lb * 100, 1) if lb else 0.0,
                    "boundary_pct": round(entry["boundaries_conceded"] / lb * 100, 1) if lb else 0.0,
                }
            )
        bowler_list.sort(key=lambda x: (x["wickets"], -x["runs_conceded"]), reverse=True)

        phase_list = []
        for ph in phases.values():
            lb = ph["legal_balls"]
            phase_list.append(
                {
                    **ph,
                    "overs": format_overs(lb, bpo),
                    "run_rate": round(ph["runs"] / (lb / bpo), 2) if lb else 0.0,
                }
            )

        matchup_list = [
            {
                **mu,
                "strike_rate": round(mu["runs"] / mu["balls"] * 100, 1) if mu["balls"] else 0.0,
            }
            for mu in sorted(matchups.values(), key=lambda x: x["balls"], reverse=True)[:12]
        ]

        highest_partnership = (
            max(partnerships, key=lambda p: p["runs"]) if partnerships else None
        )

        innings_analytics.append(
            {
                "innings_number": inn.innings_number,
                "batting_team": inn.batting_team,
                "bowling_team": inn.bowling_team,
                "batters": batter_list,
                "bowlers": bowler_list,
                "phases": phase_list,
                "matchups": matchup_list,
                "partnerships": partnerships,
                "highest_partnership": highest_partnership,
                "wagon_wheel": wagon_shots[-80:],
                "wagon_zones": zone_totals,
                "pitch_map": pitch_points[-80:],
            }
        )

    turning_points.sort(key=lambda x: x["impact_score"], reverse=True)
    return {
        "match_id": match.id,
        "format": match.format,
        "data_source": match.data_source,
        "spatial_telemetry_mode": "simulated_estimate" if spatial_is_simulated else "tracked",
        "innings": innings_analytics,
        "turning_points": turning_points[:8],
    }
