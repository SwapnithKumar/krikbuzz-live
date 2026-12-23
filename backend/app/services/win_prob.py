"""Format-aware win probability models for limited-overs and multi-day Test cricket."""

from __future__ import annotations

import math
from typing import Any

from app.services.formats import FORMAT_PRESETS, MatchFormatConfig


def compute_limited_overs_win_prob(
    *,
    innings_number: int,
    total_runs: int,
    wickets: int,
    legal_balls: int,
    format_config: MatchFormatConfig,
    target: int | None,
) -> dict[str, Any]:
    """Logistic resource/pace win probability model scaled per limited-overs format."""
    bpo = format_config.balls_per_over
    max_balls = format_config.effective_max_legal_balls or (20 * bpo)
    max_wkts = format_config.max_wickets
    wickets_in_hand = max(0, max_wkts - wickets)

    # Format-calibrated par run rate per ball
    if format_config.format_type == "T10":
        par_rpb = 10.5 / bpo
    elif format_config.format_type == "HUNDRED":
        par_rpb = 1.42
    elif format_config.format_type in {"ODI", "LIST_A", "WOMENS_ODI"}:
        par_rpb = 5.6 / bpo
    else:
        par_rpb = 8.4 / bpo

    par_total = par_rpb * max_balls

    if innings_number >= 2 and target is not None:
        runs_req = max(0, target - total_runs)
        balls_left = max(0, max_balls - legal_balls)
        if runs_req == 0:
            return {
                "model": "limited_overs_logistic_v2",
                "is_estimate": True,
                "batting_pct": 100,
                "bowling_pct": 0,
                "draw_pct": 0,
            }
        if balls_left == 0 or wickets_in_hand == 0:
            return {
                "model": "limited_overs_logistic_v2",
                "is_estimate": True,
                "batting_pct": 0,
                "bowling_pct": 100,
                "draw_pct": 0,
            }
        req_rpb = runs_req / balls_left
        z = (par_rpb - req_rpb) * (2.6 * bpo / 6.0) + (wickets_in_hand - 5) * 0.34
        prob = 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, z))))
        bat_pct = max(2, min(98, round(prob * 100)))
        return {
            "model": "limited_overs_logistic_v2",
            "is_estimate": True,
            "batting_pct": bat_pct,
            "bowling_pct": 100 - bat_pct,
            "draw_pct": 0,
        }

    if legal_balls == 0:
        return {
            "model": "limited_overs_logistic_v2",
            "is_estimate": True,
            "batting_pct": 50,
            "bowling_pct": 50,
            "draw_pct": 0,
        }
    curr_rpb = total_runs / legal_balls
    projected = curr_rpb * max_balls * (0.72 + 0.028 * wickets_in_hand)
    scale = 0.032 * (168.0 / max(60.0, par_total))
    z = (projected - par_total) * scale
    prob = 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, z))))
    bat_pct = max(12, min(88, round(prob * 100)))
    return {
        "model": "limited_overs_logistic_v2",
        "is_estimate": True,
        "batting_pct": bat_pct,
        "bowling_pct": 100 - bat_pct,
        "draw_pct": 0,
    }


def compute_test_win_prob(
    *,
    innings_number: int,
    batting_team_total: int,
    bowling_team_total: int,
    wickets: int,
    current_day: int,
    max_days: int = 5,
    target: int | None = None,
) -> dict[str, Any]:
    """3-outcome Test / First-class probability estimate (batting_win / bowling_win / draw)."""
    lead = batting_team_total - bowling_team_total
    days_left = max(0.2, (max_days - current_day) + 0.5)
    wickets_in_hand = max(0, 10 - wickets)

    if innings_number == 4 and target is not None:
        runs_needed = max(0, target - batting_team_total)
        if runs_needed == 0:
            return {
                "model": "test_3outcome_v1",
                "is_estimate": True,
                "batting_pct": 100,
                "bowling_pct": 0,
                "draw_pct": 0,
            }
        # Rough Test 4th-innings difficulty
        score_bat = max(-6.0, min(6.0, (wickets_in_hand - 5) * 0.45 + (180 - runs_needed) * 0.015))
        raw_bat = 1.0 / (1.0 + math.exp(-score_bat))
        draw_prob = max(0.05, min(0.45, days_left * 0.14 - (10 - wickets_in_hand) * 0.03))
        bat_pct = max(2, min(92, round(raw_bat * (1 - draw_prob) * 100)))
        draw_pct = max(2, min(55, round(draw_prob * 100)))
        bowl_pct = max(2, 100 - bat_pct - draw_pct)
        return {
            "model": "test_3outcome_v1",
            "is_estimate": True,
            "batting_pct": bat_pct,
            "bowling_pct": bowl_pct,
            "draw_pct": draw_pct,
        }

    # Days 1-4 / Innings 1-3: blend lead/deficit, wickets, and remaining days
    draw_base = max(0.10, min(0.50, 0.16 + (days_left - 2.0) * 0.06))
    strength = lead * 0.008 + (wickets_in_hand - 5) * 0.18
    p_bat_rel = 1.0 / (1.0 + math.exp(-max(-5.0, min(5.0, strength))))
    draw_pct = round(draw_base * 100)
    remaining = 100 - draw_pct
    bat_pct = max(5, min(remaining - 5, round(remaining * p_bat_rel)))
    bowl_pct = remaining - bat_pct
    return {
        "model": "test_3outcome_v1",
        "is_estimate": True,
        "batting_pct": bat_pct,
        "bowling_pct": bowl_pct,
        "draw_pct": draw_pct,
    }


def compute_format_win_probability(
    *,
    format_config: MatchFormatConfig | None,
    innings_number: int,
    total_runs: int,
    wickets: int,
    legal_balls: int,
    target: int | None,
    batting_team_total: int = 0,
    bowling_team_total: int = 0,
    current_day: int = 1,
) -> dict[str, Any]:
    cfg = format_config or FORMAT_PRESETS["T20"]
    if cfg.is_multi_day:
        return compute_test_win_prob(
            innings_number=innings_number,
            batting_team_total=batting_team_total or total_runs,
            bowling_team_total=bowling_team_total,
            wickets=wickets,
            current_day=current_day,
            max_days=cfg.maximum_match_days,
            target=target,
        )
    return compute_limited_overs_win_prob(
        innings_number=innings_number,
        total_runs=total_runs,
        wickets=wickets,
        legal_balls=legal_balls,
        format_config=cfg,
        target=target,
    )
