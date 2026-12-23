"""Pure cricket scoring rules engine — zero database or network I/O.

Supports configurable formats via MatchFormatConfig (Test, ODI, T20, T10, The Hundred,
First-class, List A, Women's, Youth), all standard Laws of Cricket extras, structured
dismissals, free-hit restrictions, penalty runs, overthrows, dead balls, and
multi-innings / declaration / follow-on / Super Over progression.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.services.formats import FORMAT_PRESETS, MatchFormatConfig

ExtraType = Literal["wide", "no_ball", "bye", "leg_bye", "penalty"]
PredictionBucket = Literal["0-5", "6-10", "11+"]
DismissalType = Literal[
    "bowled",
    "caught",
    "caught_and_bowled",
    "caught_behind",
    "lbw",
    "run_out",
    "stumped",
    "hit_wicket",
    "retired_hurt",
    "retired_out",
    "timed_out",
    "obstructing_field",
    "hit_ball_twice",
    "handled_ball",
]
ReviewOutcome = Literal["upheld", "overturned", "umpires_call"]

ORDERED_BUCKETS: tuple[PredictionBucket, ...] = ("0-5", "6-10", "11+")
ILLEGAL_EXTRA_TYPES: frozenset[str] = frozenset({"wide", "no_ball"})
ALL_EXTRA_TYPES: frozenset[str] = frozenset({"wide", "no_ball", "bye", "leg_bye", "penalty"})

ALL_DISMISSAL_TYPES: frozenset[str] = frozenset(
    {
        "bowled",
        "caught",
        "caught_and_bowled",
        "caught_behind",
        "lbw",
        "run_out",
        "stumped",
        "hit_wicket",
        "retired_hurt",
        "retired_out",
        "timed_out",
        "obstructing_field",
        "hit_ball_twice",
        "handled_ball",
    }
)

# Per Laws of Cricket: dismissals NOT credited to the bowler
NON_BOWLER_DISMISSALS: frozenset[str] = frozenset(
    {
        "run_out",
        "retired_hurt",
        "retired_out",
        "timed_out",
        "obstructing_field",
        "hit_ball_twice",
        "handled_ball",
    }
)

# Dismissals allowed on specific illegal / free-hit deliveries
VALID_NO_BALL_DISMISSALS: frozenset[str] = frozenset(
    {"run_out", "hit_ball_twice", "obstructing_field"}
)
VALID_WIDE_DISMISSALS: frozenset[str] = frozenset(
    {"run_out", "stumped", "hit_wicket", "obstructing_field"}
)
VALID_FREE_HIT_DISMISSALS: frozenset[str] = frozenset(
    {"run_out", "hit_ball_twice", "obstructing_field"}
)

MAX_WICKETS = 10
BALLS_PER_OVER = 6


@dataclass(frozen=True)
class DismissalInfo:
    """Structured cricket dismissal metadata."""

    dismissal_type: str
    dismissed_batter: str
    dismissed_batter_id: str | None = None
    bowler_credited: bool = True
    counts_as_wicket: bool = True
    fielder_id: str | None = None
    fielder_name: str | None = None
    review_outcome: str | None = None

    def format_text(self, bowler_name: str) -> str:
        dt = self.dismissal_type
        f = self.fielder_name
        if dt == "bowled":
            return f"b {bowler_name}"
        if dt == "caught_and_bowled":
            return f"c & b {bowler_name}"
        if dt in {"caught", "caught_behind"}:
            return f"c {f} b {bowler_name}" if f else f"c sub b {bowler_name}"
        if dt == "lbw":
            return f"lbw b {bowler_name}"
        if dt == "stumped":
            return f"st {f} b {bowler_name}" if f else f"st b {bowler_name}"
        if dt == "hit_wicket":
            return f"hit wicket b {bowler_name}"
        if dt == "run_out":
            return f"run out ({f})" if f else "run out"
        if dt == "retired_hurt":
            return "retired hurt"
        if dt == "retired_out":
            return "retired out"
        if dt == "timed_out":
            return "timed out"
        if dt == "obstructing_field":
            return "obstructing the field"
        if dt == "hit_ball_twice":
            return "hit the ball twice"
        if dt == "handled_ball":
            return "handled the ball"
        return dt.replace("_", " ")


def is_bowler_credited_wicket(wicket_type: str | None) -> bool:
    """Return True if the dismissal is credited to the bowler under Laws of Cricket."""
    if not wicket_type:
        return False
    return wicket_type not in NON_BOWLER_DISMISSALS


def dismissal_counts_as_wicket(wicket_type: str | None) -> bool:
    """retired_hurt does NOT add to team wickets fallen (batter may return)."""
    if not wicket_type:
        return False
    return wicket_type != "retired_hurt"


@dataclass(frozen=True)
class DeliveryInput:
    batter_runs: int = 0
    extras: int = 0
    extra_type: ExtraType | None = None
    penalty_runs: int = 0
    overthrows: int = 0
    is_dead_ball: bool = False
    is_free_hit: bool = False
    wicket: bool = False
    wicket_type: str | None = None
    striker: str = "Batter 1"
    non_striker: str = "Batter 2"
    bowler: str = "Bowler 1"
    dismissed_batter: str | None = None
    fielder_name: str | None = None
    fielder_id: str | None = None
    review_outcome: str | None = None
    shot_zone: str | None = None
    shot_angle: float | None = None
    shot_distance: float | None = None
    pitch_line: str | None = None
    pitch_length: str | None = None

    def validate(self, *, is_free_hit_ball: bool = False) -> None:
        if self.batter_runs < 0 or self.batter_runs > 10:
            raise ValueError(f"batter_runs must be between 0 and 10, got {self.batter_runs}")
        if self.extras < 0 or self.extras > 10:
            raise ValueError(f"extras must be between 0 and 10, got {self.extras}")
        if self.penalty_runs < 0 or self.penalty_runs > 10:
            raise ValueError(f"penalty_runs must be between 0 and 10, got {self.penalty_runs}")
        if self.overthrows < 0 or self.overthrows > 6:
            raise ValueError(f"overthrows must be between 0 and 6, got {self.overthrows}")
        if self.extra_type is not None and self.extra_type not in ALL_EXTRA_TYPES:
            raise ValueError(f"Unsupported extra_type: {self.extra_type}")
        if self.extra_type == "wide" and self.batter_runs != 0:
            raise ValueError("A wide delivery cannot include batter_runs")
        if self.extra_type in {"bye", "leg_bye"} and self.batter_runs != 0:
            raise ValueError(f"A {self.extra_type} delivery cannot include batter_runs")
        if self.extra_type in {"wide", "no_ball", "bye", "leg_bye", "penalty"} and self.extras < 1:
            raise ValueError(f"A {self.extra_type} delivery must include at least 1 extra run")
        if self.extra_type is None and self.extras != 0:
            raise ValueError("extras cannot be positive without extra_type")
        if self.is_dead_ball and (self.batter_runs > 0 or self.wicket):
            raise ValueError("A dead ball cannot award batter runs or dismiss a batter")
        if self.review_outcome is not None and self.review_outcome not in {
            "upheld",
            "overturned",
            "umpires_call",
        }:
            raise ValueError(f"Invalid review_outcome: {self.review_outcome}")

        # DRS overturned dismissal cancels wicket
        effective_wicket = self.wicket and self.review_outcome != "overturned"
        if effective_wicket:
            wt = self.wicket_type or "caught"
            if wt not in ALL_DISMISSAL_TYPES:
                raise ValueError(f"Unsupported wicket_type: {wt}")
            # Strictly enforce Laws of Cricket on illegal deliveries (fixed no_ball bug!)
            if self.extra_type == "no_ball" and wt not in VALID_NO_BALL_DISMISSALS:
                raise ValueError(f"Invalid wicket_type '{wt}' on a no_ball")
            if self.extra_type == "wide" and wt not in VALID_WIDE_DISMISSALS:
                raise ValueError(f"Invalid wicket_type '{wt}' on a wide")
            if (is_free_hit_ball or self.is_free_hit) and wt not in VALID_FREE_HIT_DISMISSALS:
                raise ValueError(f"Invalid wicket_type '{wt}' on a free hit")


@dataclass(frozen=True)
class InningsSnapshot:
    total_runs: int
    wickets: int
    legal_balls: int
    overs_per_innings: int = 20
    target: int | None = None
    balls_per_over: int = BALLS_PER_OVER
    max_legal_balls: int | None = None
    max_wickets: int = MAX_WICKETS
    is_free_hit_next: bool = False
    is_unlimited_overs: bool = False
    format_config: MatchFormatConfig | None = None

    @property
    def effective_balls_per_over(self) -> int:
        if self.format_config is not None:
            return self.format_config.balls_per_over
        return self.balls_per_over

    @property
    def effective_max_balls(self) -> int | None:
        if self.is_unlimited_overs:
            return None
        if self.max_legal_balls is not None:
            return self.max_legal_balls
        if self.format_config is not None:
            return self.format_config.effective_max_legal_balls
        return self.overs_per_innings * self.effective_balls_per_over

    @property
    def effective_max_wickets(self) -> int:
        if self.format_config is not None:
            return self.format_config.max_wickets
        return self.max_wickets


@dataclass(frozen=True)
class ScoredDelivery:
    over_number: int
    ball_number: int
    batter_runs: int
    extras: int
    penalty_runs: int
    overthrows: int
    total_runs: int
    extra_type: ExtraType | None
    is_legal: bool
    is_dead_ball: bool
    is_free_hit: bool
    next_ball_free_hit: bool
    wicket: bool
    wicket_type: str | None
    dismissed_batter: str | None
    bowler_credited: bool
    counts_as_wicket: bool
    strike_rotated: bool
    dismissal: DismissalInfo | None
    new_total_runs: int
    new_wickets: int
    new_legal_balls: int
    overs_display: str
    run_rate: float
    over_completed: bool
    innings_completed: bool
    target_achieved: bool
    runs_required: int | None
    required_run_rate: float | None
    phase: str


def is_legal_delivery(extra_type: ExtraType | None, *, is_dead_ball: bool = False) -> bool:
    """Wides, no-balls, penalty-only events, and dead balls do not count as legal deliveries."""
    if is_dead_ball:
        return False
    return extra_type not in ILLEGAL_EXTRA_TYPES and extra_type != "penalty"


def format_overs(legal_balls: int, balls_per_over: int = BALLS_PER_OVER) -> str:
    """Format legal balls in cricket notation (e.g. 15 @ 6 -> '2.3', 12 @ 5 -> '2.2')."""
    if legal_balls < 0:
        raise ValueError("legal_balls cannot be negative")
    return f"{legal_balls // balls_per_over}.{legal_balls % balls_per_over}"


def calculate_run_rate(
    total_runs: int, legal_balls: int, balls_per_over: int = BALLS_PER_OVER
) -> float:
    """Run Rate = Total Runs / (Legal Balls / balls_per_over), rounded to 2 decimals."""
    if legal_balls <= 0:
        return 0.0
    overs = legal_balls / balls_per_over
    return round(total_runs / overs, 2)


def calculate_required_run_rate(
    target: int | None,
    total_runs: int,
    legal_balls: int,
    overs_per_innings: int | None,
    balls_per_over: int = BALLS_PER_OVER,
    max_legal_balls: int | None = None,
) -> tuple[int | None, float | None]:
    if target is None:
        return None, None
    runs_required = max(0, target - total_runs)
    if runs_required == 0:
        return 0, 0.0
    if max_legal_balls is not None:
        balls_remaining = max(0, max_legal_balls - legal_balls)
    elif overs_per_innings is None:
        # Unlimited overs format (e.g., Test 4th innings) — no required run rate cap
        return runs_required, None
    else:
        balls_remaining = max(0, overs_per_innings * balls_per_over - legal_balls)
    if balls_remaining == 0:
        return runs_required, None
    rrr = round(runs_required / (balls_remaining / balls_per_over), 2)
    return runs_required, rrr


def current_over_number(legal_balls: int, balls_per_over: int = BALLS_PER_OVER) -> int:
    """1-indexed over (or 5-ball set in The Hundred) currently in progress."""
    return (legal_balls // balls_per_over) + 1


def bucket_for_runs(runs: int) -> PredictionBucket:
    if runs < 0:
        raise ValueError("Over runs cannot be negative")
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def score_prediction(predicted_bucket: str, actual_runs: int) -> tuple[PredictionBucket, int]:
    """Return (actual_bucket, points): 10 exact, 3 adjacent, 0 non-adjacent."""
    if predicted_bucket not in ORDERED_BUCKETS:
        raise ValueError(f"Invalid prediction bucket: {predicted_bucket}")
    actual = bucket_for_runs(actual_runs)
    diff = abs(ORDERED_BUCKETS.index(predicted_bucket) - ORDERED_BUCKETS.index(actual))
    if diff == 0:
        return actual, 10
    if diff == 1:
        return actual, 3
    return actual, 0


def should_rotate_strike(
    *,
    batter_runs: int,
    extras: int,
    extra_type: ExtraType | None,
    overthrows: int,
    over_completed: bool,
    is_dead_ball: bool = False,
) -> bool:
    """Centralized strike rotation rule under Laws of Cricket."""
    if is_dead_ball:
        return False
    running_runs = batter_runs + overthrows
    if extra_type in {"bye", "leg_bye"}:
        running_runs += extras
    elif extra_type == "wide" and extras > 1:
        # Extra runs run on a wide rotate strike on odd additional runs
        running_runs += extras - 1
    rotated = (running_runs % 2) == 1
    if over_completed:
        rotated = not rotated
    return rotated


def compute_match_result(
    *,
    format_config: MatchFormatConfig,
    innings_scores: list[dict],
    team_a: str,
    team_b: str,
    status: str = "completed",
) -> tuple[str | None, str | None, str]:
    """Determine (winner_team, result_type, result_text) across Test and limited-overs formats."""
    if status == "abandoned":
        return None, "abandoned", "Match abandoned without a ball bowled"
    if status == "no_result":
        return None, "no_result", "No result"

    if not innings_scores:
        return None, None, "Match scheduled"

    if format_config.is_multi_day:
        totals: dict[str, int] = {team_a: 0, team_b: 0}
        inn_count: dict[str, int] = {team_a: 0, team_b: 0}
        for inn in innings_scores:
            bt = inn["batting_team"]
            totals[bt] = totals.get(bt, 0) + int(inn.get("total_runs", inn.get("runs", 0)))
            inn_count[bt] = inn_count.get(bt, 0) + 1
        if len(innings_scores) < 3:
            lead = totals[team_a] - totals[team_b]
            if lead == 0:
                return None, "draw", "Match drawn"
            leader = team_a if lead > 0 else team_b
            return None, "draw", f"Match drawn ({leader} led by {abs(lead)} runs)"

        last_inn = innings_scores[-1]
        last_bat = last_inn["batting_team"]
        other = team_b if last_bat == team_a else team_a
        if totals[last_bat] > totals[other]:
            wkt_left = format_config.max_wickets - int(last_inn.get("wickets", 0))
            return last_bat, "win_by_wickets", f"{last_bat} won by {wkt_left} wicket(s)"
        if totals[other] > totals[last_bat]:
            margin = totals[other] - totals[last_bat]
            if inn_count.get(other, 0) < inn_count.get(last_bat, 0):
                return (
                    other,
                    "win_by_innings",
                    f"{other} won by an innings and {margin} run(s)",
                )
            return other, "win_by_runs", f"{other} won by {margin} run(s)"
        return None, "tie", "Match tied"

    # Limited-overs formats (regular innings 1 & 2)
    if len(innings_scores) < 2:
        return None, "no_result", "No result"
    inn1, inn2 = innings_scores[0], innings_scores[1]
    r1 = int(inn1.get("total_runs", inn1.get("runs", 0)))
    r2 = int(inn2.get("total_runs", inn2.get("runs", 0)))
    w2 = int(inn2.get("wickets", 0))
    target = inn2.get("target") or (r1 + 1)
    if r2 >= target:
        wkt_left = max(1, format_config.max_wickets - w2)
        return inn2["batting_team"], "win_by_wickets", f"{inn2['batting_team']} won by {wkt_left} wicket(s)"
    if r2 == target - 1:
        return None, "tie", "Match tied"
    margin = (target - 1) - r2
    return inn1["batting_team"], "win_by_runs", f"{inn1['batting_team']} won by {margin} run(s)"


def apply_delivery(state: InningsSnapshot, delivery: DeliveryInput) -> ScoredDelivery:
    """Purely compute the next innings state from a validated delivery."""
    delivery.validate(is_free_hit_ball=state.is_free_hit_next)

    bpo = state.effective_balls_per_over
    fmt = state.format_config or FORMAT_PRESETS["T20"]

    is_free_hit_now = state.is_free_hit_next or delivery.is_free_hit
    legal = is_legal_delivery(delivery.extra_type, is_dead_ball=delivery.is_dead_ball)
    over_number = current_over_number(state.legal_balls, bpo)
    ball_in_over_before = state.legal_balls % bpo
    ball_number = ball_in_over_before + 1

    # Dead ball leaves score, balls, and wickets unchanged
    if delivery.is_dead_ball:
        total_runs = 0
        new_total_runs = state.total_runs
        new_wickets = state.wickets
        new_legal_balls = state.legal_balls
        effective_wicket = False
        bowler_credited = False
        counts_wkt = False
        dismissed = None
        dismissal_obj = None
        next_free_hit = state.is_free_hit_next
    else:
        total_runs = delivery.batter_runs + delivery.extras + delivery.penalty_runs + delivery.overthrows
        new_total_runs = state.total_runs + total_runs
        effective_wicket = delivery.wicket and delivery.review_outcome != "overturned"
        counts_wkt = effective_wicket and dismissal_counts_as_wicket(delivery.wicket_type)
        bowler_credited = effective_wicket and is_bowler_credited_wicket(delivery.wicket_type)
        new_wickets = state.wickets + (1 if counts_wkt else 0)
        if new_wickets > state.effective_max_wickets:
            raise ValueError(f"Wickets cannot exceed {state.effective_max_wickets} in an innings")
        new_legal_balls = state.legal_balls + (1 if legal else 0)
        dismissed = (
            (delivery.dismissed_batter or delivery.striker) if effective_wicket else None
        )
        dismissal_obj = (
            DismissalInfo(
                dismissal_type=delivery.wicket_type or "caught",
                dismissed_batter=dismissed or delivery.striker,
                bowler_credited=bowler_credited,
                counts_as_wicket=counts_wkt,
                fielder_id=delivery.fielder_id,
                fielder_name=delivery.fielder_name,
                review_outcome=delivery.review_outcome,
            )
            if effective_wicket
            else None
        )
        # Free hit carries forward on no-ball (or remains active if wide/no-ball bowled on free hit)
        if fmt.extra_run_rules.free_hit_on_no_ball and delivery.extra_type == "no_ball":
            next_free_hit = True
        elif is_free_hit_now and not legal:
            next_free_hit = True
        else:
            next_free_hit = False

    over_completed = legal and (new_legal_balls % bpo == 0)
    max_balls = state.effective_max_balls
    target_achieved = state.target is not None and new_total_runs >= state.target
    all_out = new_wickets >= state.effective_max_wickets
    balls_exhausted = max_balls is not None and new_legal_balls >= max_balls
    innings_completed = target_achieved or all_out or balls_exhausted

    runs_required, req_rr = calculate_required_run_rate(
        state.target,
        new_total_runs,
        new_legal_balls,
        state.overs_per_innings if max_balls is not None else None,
        balls_per_over=bpo,
        max_legal_balls=max_balls,
    )

    strike_rot = should_rotate_strike(
        batter_runs=delivery.batter_runs,
        extras=delivery.extras,
        extra_type=delivery.extra_type,
        overthrows=delivery.overthrows,
        over_completed=over_completed,
        is_dead_ball=delivery.is_dead_ball,
    )

    return ScoredDelivery(
        over_number=over_number,
        ball_number=ball_number,
        batter_runs=delivery.batter_runs,
        extras=delivery.extras,
        penalty_runs=delivery.penalty_runs,
        overthrows=delivery.overthrows,
        total_runs=total_runs,
        extra_type=delivery.extra_type,
        is_legal=legal,
        is_dead_ball=delivery.is_dead_ball,
        is_free_hit=is_free_hit_now,
        next_ball_free_hit=next_free_hit,
        wicket=effective_wicket,
        wicket_type=(delivery.wicket_type or "caught") if effective_wicket else None,
        dismissed_batter=dismissed,
        bowler_credited=bowler_credited,
        counts_as_wicket=counts_wkt,
        strike_rotated=strike_rot,
        dismissal=dismissal_obj,
        new_total_runs=new_total_runs,
        new_wickets=new_wickets,
        new_legal_balls=new_legal_balls,
        overs_display=format_overs(new_legal_balls, bpo),
        run_rate=calculate_run_rate(new_total_runs, new_legal_balls, bpo),
        over_completed=over_completed,
        innings_completed=innings_completed,
        target_achieved=target_achieved,
        runs_required=runs_required,
        required_run_rate=req_rr,
        phase=fmt.phase_for_over(over_number),
    )
