"""Duckworth-Lewis-Stern (DLS) simplified resource-curve target adjustment utility.

Provides transparent, clearly-labeled DLS-style revised target calculations for
rain-interrupted limited-overs matches using standard ICC resource percentage tables
(approximation clearly labeled as an estimate when official DLS software is unavailable).
"""

from __future__ import annotations

from dataclasses import dataclass

# Simplified ICC DLS-inspired remaining resource percentages by (overs_left, wickets_lost)
# Anchored at 50 overs (100% -> 0%) and scaled proportionally for shorter formats.
_BASE_50_OVER_CURVE: dict[int, tuple[float, ...]] = {
    # wickets_lost: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9
    50: (100.0, 93.4, 85.1, 74.9, 62.7, 49.0, 34.9, 22.0, 11.9, 4.7),
    40: (89.3, 84.2, 77.8, 69.6, 59.5, 47.6, 34.5, 22.0, 11.9, 4.7),
    30: (75.1, 71.8, 67.3, 61.6, 54.1, 44.7, 33.6, 21.8, 11.9, 4.7),
    20: (56.6, 54.8, 52.4, 49.1, 44.6, 38.6, 30.8, 21.2, 11.9, 4.7),
    15: (45.2, 44.1, 42.6, 40.5, 37.6, 33.5, 27.9, 20.4, 11.8, 4.7),
    10: (32.1, 31.6, 30.8, 29.8, 28.3, 26.1, 22.8, 17.9, 11.4, 4.7),
    5: (17.2, 17.0, 16.8, 16.5, 16.1, 15.4, 14.3, 12.5, 9.4, 4.6),
    0: (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
}

_ANCHOR_OVERS = sorted(_BASE_50_OVER_CURVE.keys())


def resource_remaining_pct(
    overs_remaining: float,
    wickets_lost: int,
    max_overs: int = 50,
) -> float:
    """Estimate percentage of batting resources remaining (0..100)."""
    w = max(0, min(9, wickets_lost))
    if wickets_lost >= 10 or overs_remaining <= 0:
        return 0.0
    # Normalize shorter formats (T20/T10) onto the 50-over resource curve
    scale = 50.0 / max(1.0, float(max_overs))
    equiv_overs = max(0.0, min(50.0, overs_remaining * scale))

    for i in range(len(_ANCHOR_OVERS) - 1):
        lo, hi = _ANCHOR_OVERS[i], _ANCHOR_OVERS[i + 1]
        if lo <= equiv_overs <= hi:
            frac = (equiv_overs - lo) / max(1e-9, hi - lo)
            v_lo = _BASE_50_OVER_CURVE[lo][w]
            v_hi = _BASE_50_OVER_CURVE[hi][w]
            return round(v_lo + (v_hi - v_lo) * frac, 2)
    return _BASE_50_OVER_CURVE[50][w]


@dataclass(frozen=True)
class DLSResult:
    revised_target: int
    par_score: int
    team1_resources_pct: float
    team2_resources_pct: float
    original_overs: int
    revised_overs: int
    methodology: str = "simplified_dls_resource_curve"


def calculate_dls_target(
    *,
    team1_score: int,
    original_overs: int,
    team2_revised_overs: int,
    team2_overs_used_at_stop: float = 0.0,
    team2_wickets_at_stop: int = 0,
    g50_par: int = 245,
) -> DLSResult:
    """Calculate revised DLS target for a rain-shortened 2nd innings."""
    r1 = 100.0
    total_lost_res = resource_remaining_pct(
        max(0.0, original_overs - team2_overs_used_at_stop),
        team2_wickets_at_stop,
        max_overs=original_overs,
    )
    new_rem_overs = max(0.0, team2_revised_overs - team2_overs_used_at_stop)
    new_rem_res = resource_remaining_pct(
        new_rem_overs,
        team2_wickets_at_stop,
        max_overs=original_overs,
    )
    r2 = max(1.0, round(100.0 - (total_lost_res - new_rem_res), 2))

    if r2 < r1:
        par = int(team1_score * (r2 / r1))
    else:
        par = int(team1_score + g50_par * ((r2 - r1) / 100.0))

    return DLSResult(
        revised_target=par + 1,
        par_score=par,
        team1_resources_pct=r1,
        team2_resources_pct=r2,
        original_overs=original_overs,
        revised_overs=team2_revised_overs,
    )
