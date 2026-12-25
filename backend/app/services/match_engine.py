"""Core transactional match engine — scoring, cycle rollover, outbox, and read models."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AdvancedPrediction,
    AICommentary,
    Ball,
    Innings,
    InningsSummary,
    Match,
    OutboxEvent,
    Prediction,
)
from app.services.formats import get_format_config
from app.services.rosters import get_roster, lookup_player_id
from app.services.scoring import (
    DeliveryInput,
    DismissalInfo,
    InningsSnapshot,
    apply_delivery,
    calculate_required_run_rate,
    calculate_run_rate,
    current_over_number,
    format_overs,
    score_prediction,
)
from app.services.win_prob import compute_format_win_probability

logger = logging.getLogger(__name__)


@dataclass
class CommitBallResult:
    ball_event: dict[str, Any]
    ball_id: str
    match_id: str
    cycle: int
    innings_number: int
    over_completed: bool
    innings_completed: bool
    completed_innings_id: str | None
    completed_innings_batting_team: str | None
    match_cycle_rolled_over: bool
    settled_predictions: list[dict[str, Any]]
    outbox_ids: list[str]


def _event_tag_and_image(
    batter_runs: int, extra_type: str | None, wicket: bool
) -> tuple[str, str | None]:
    if wicket:
        return "wicket", "/moments/wicket.svg"
    if extra_type in {"wide", "no_ball", "bye", "leg_bye"}:
        return extra_type, None
    if batter_runs == 6:
        return "six", "/moments/six.svg"
    if batter_runs == 4:
        return "four", "/moments/four.svg"
    return "normal", None


def _prune_old_rollover_cycles(
    db: Session, match_id: str, keep_from_cycle: int, now: datetime
) -> None:
    """Keep only the current and immediately preceding cycle for auto-rolling demo matches."""
    if keep_from_cycle <= 1:
        return
    old_ball_ids = select(Ball.id).where(Ball.match_id == match_id, Ball.cycle < keep_from_cycle)
    db.execute(delete(AICommentary).where(AICommentary.ball_id.in_(old_ball_ids)))
    db.execute(delete(Ball).where(Ball.match_id == match_id, Ball.cycle < keep_from_cycle))
    db.execute(delete(Innings).where(Innings.match_id == match_id, Innings.cycle < keep_from_cycle))
    db.execute(
        delete(InningsSummary).where(
            InningsSummary.match_id == match_id, InningsSummary.cycle < keep_from_cycle
        )
    )
    db.execute(
        delete(Prediction).where(
            Prediction.match_id == match_id, Prediction.cycle < keep_from_cycle
        )
    )
    db.execute(
        delete(AdvancedPrediction).where(
            AdvancedPrediction.match_id == match_id,
            AdvancedPrediction.cycle < keep_from_cycle,
        )
    )
    outbox_cutoff = now - timedelta(hours=1)
    db.execute(
        delete(OutboxEvent).where(
            OutboxEvent.aggregate_id == match_id,
            OutboxEvent.published_at.is_not(None),
            OutboxEvent.published_at < outbox_cutoff,
        )
    )


def compute_player_of_match(
    db: Session, match_id: str, cycle: int
) -> tuple[str | None, str | None]:
    """Compute Player of the Match from persisted ball ledger (runs + 25*wickets + boundary bonus)."""
    card = compute_scorecard(db, match_id, cycle=cycle)
    impact: dict[str, dict[str, Any]] = {}
    for inn_c in card["innings"]:
        for b in inn_c.get("batting", []):
            entry = impact.setdefault(b["name"], {"score": 0, "team": inn_c["batting_team"]})
            entry["score"] += int(b["runs"]) + int(b["fours"]) + int(b["sixes"]) * 2
        for bw in inn_c.get("bowling", []):
            entry = impact.setdefault(bw["name"], {"score": 0, "team": inn_c["bowling_team"]})
            entry["score"] += int(bw["wickets"]) * 25
    if not impact:
        return None, None
    winner_name, meta = max(impact.items(), key=lambda kv: kv[1]["score"])
    return lookup_player_id(meta["team"], winner_name), winner_name


def serialize_ball(
    ball: Ball,
    overs_per_innings: int = 20,
    commentary: str | None = None,
    commentary_provider: str | None = None,
    balls_per_over: int = 6,
    max_legal_balls: int | None = None,
) -> dict[str, Any]:
    runs_required, req_rr = calculate_required_run_rate(
        ball.score_target,
        ball.score_runs,
        ball.score_legal_balls,
        overs_per_innings,
        balls_per_over=balls_per_over,
        max_legal_balls=max_legal_balls,
    )
    ts = ball.created_at
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    return {
        "type": "ball",
        "id": ball.id,
        "seq": ball.seq,
        "match_id": ball.match_id,
        "cycle": ball.cycle,
        "innings": ball.innings_number,
        "over": ball.over_number,
        "ball": ball.ball_number,
        "runs": ball.batter_runs,
        "batter_runs": ball.batter_runs,
        "extras": ball.extras,
        "penalty_runs": getattr(ball, "penalty_runs", 0) or 0,
        "overthrows": getattr(ball, "overthrows", 0) or 0,
        "extra_type": ball.extra_type,
        "total_runs": ball.total_runs,
        "is_legal": ball.is_legal,
        "is_dead_ball": bool(getattr(ball, "is_dead_ball", False)),
        "is_free_hit": bool(getattr(ball, "is_free_hit", False)),
        "wicket": ball.wicket,
        "wicket_type": ball.wicket_type,
        "bowler_credited": bool(getattr(ball, "bowler_credited", True)),
        "fielder_name": getattr(ball, "fielder_name", None),
        "review_outcome": getattr(ball, "review_outcome", None),
        "dismissed_batter_id": ball.dismissed_batter_id,
        "dismissed_batter": ball.dismissed_batter,
        "striker_id": ball.striker_id,
        "striker": ball.striker,
        "non_striker_id": ball.non_striker_id,
        "non_striker": ball.non_striker,
        "bowler_id": ball.bowler_id,
        "bowler": ball.bowler,
        "phase": getattr(ball, "phase", None),
        "event_tag": ball.event_tag,
        "image_url": ball.image_url,
        "commentary": commentary,
        "commentary_provider": commentary_provider,
        "score": {
            "runs": ball.score_runs,
            "wickets": ball.score_wickets,
            "overs": format_overs(ball.score_legal_balls, balls_per_over),
            "legal_balls": ball.score_legal_balls,
            "run_rate": calculate_run_rate(ball.score_runs, ball.score_legal_balls, balls_per_over),
            "target": ball.score_target,
            "runs_required": runs_required,
            "required_run_rate": req_rr,
        },
        "timestamp": ts.isoformat(),
    }


def first_innings_teams(match: Match) -> tuple[str, str]:
    """Derive (batting_first, bowling_first) respecting toss_winner and toss_decision."""
    if match.toss_winner and match.toss_decision:
        other = match.team_b if match.toss_winner == match.team_a else match.team_a
        if match.toss_decision == "bat":
            return match.toss_winner, other
        return other, match.toss_winner
    return match.team_a, match.team_b


def compute_win_probability(
    *,
    innings_number: int,
    total_runs: int,
    wickets: int,
    legal_balls: int,
    overs_per_innings: int,
    target: int | None,
) -> tuple[int, int]:
    """Return (batting_team_pct, bowling_team_pct) using the centralized format-aware model."""
    cfg = get_format_config("T20", overs_per_innings=overs_per_innings)
    res = compute_format_win_probability(
        format_config=cfg,
        innings_number=innings_number,
        total_runs=total_runs,
        wickets=wickets,
        legal_balls=legal_balls,
        target=target,
    )
    return int(res["batting_pct"]), int(res["bowling_pct"])


def compute_projected_score(
    total_runs: int,
    wickets: int,
    legal_balls: int,
    overs_per_innings: int,
    balls_per_over: int = 6,
    max_wickets: int = 10,
) -> int | None:
    if legal_balls < balls_per_over:
        return None
    wickets_in_hand = max(0, max_wickets - wickets)
    crr = total_runs / (legal_balls / balls_per_over)
    rem_overs = max(0.0, (overs_per_innings * balls_per_over - legal_balls) / balls_per_over)
    accel = 0.85 + 0.025 * wickets_in_hand
    return round(total_runs + rem_overs * crr * accel)


def get_active_innings(db: Session, match: Match) -> Innings:
    innings = db.scalar(
        select(Innings).where(
            Innings.match_id == match.id,
            Innings.cycle == match.current_cycle,
            Innings.innings_number == match.current_innings,
        )
    )
    if innings is None:
        bat_first, bowl_first = first_innings_teams(match)
        batting = bat_first if match.current_innings == 1 else bowl_first
        bowling = bowl_first if match.current_innings == 1 else bat_first
        innings = Innings(
            match_id=match.id,
            cycle=match.current_cycle,
            innings_number=match.current_innings,
            batting_team=batting,
            bowling_team=bowling,
            total_runs=0,
            wickets=0,
            legal_balls=0,
            target=None,
            status="in_progress",
        )
        try:
            with db.begin_nested():
                db.add(innings)
                db.flush()
        except IntegrityError:
            innings = db.scalar(
                select(Innings).where(
                    Innings.match_id == match.id,
                    Innings.cycle == match.current_cycle,
                    Innings.innings_number == match.current_innings,
                )
            )
            assert innings is not None
    return innings


def derive_crease_state(db: Session, match: Match, innings: Innings) -> tuple[str, str, str]:
    """Deterministically reconstruct (striker, non_striker, bowler) from persisted ball history."""
    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    bpo = cfg.balls_per_over
    batting_roster = get_roster(innings.batting_team)["batters"]
    bowling_roster = get_roster(innings.bowling_team)["bowlers"]

    balls = db.scalars(
        select(Ball)
        .where(
            Ball.match_id == match.id,
            Ball.innings_id == innings.id,
        )
        .order_by(Ball.seq.asc())
    ).all()

    striker = batting_roster[0]
    non_striker = batting_roster[1]
    next_batter_idx = 2

    for b in balls:
        running_runs = b.batter_runs + (getattr(b, "overthrows", 0) or 0)
        if b.extra_type in {"bye", "leg_bye"}:
            running_runs += b.extras
        elif b.extra_type == "wide" and b.extras > 1:
            running_runs += b.extras - 1
        if running_runs % 2 == 1:
            striker, non_striker = non_striker, striker

        if b.wicket and next_batter_idx < len(batting_roster):
            incoming = batting_roster[next_batter_idx]
            next_batter_idx += 1
            if b.dismissed_batter == non_striker:
                non_striker = incoming
            else:
                striker = incoming

        if b.is_legal and b.score_legal_balls % bpo == 0:
            striker, non_striker = non_striker, striker

    current_over_idx = innings.legal_balls // bpo
    bowler = bowling_roster[current_over_idx % len(bowling_roster)]
    return striker, non_striker, bowler


def settle_over_predictions(
    db: Session,
    match_id: str,
    cycle: int,
    innings_number: int,
    over_number: int,
) -> list[dict[str, Any]]:
    """Atomically settle all pending predictions for a completed over inside the caller's tx."""
    pending = db.scalars(
        select(Prediction).where(
            Prediction.match_id == match_id,
            Prediction.cycle == cycle,
            Prediction.innings == innings_number,
            Prediction.over_number == over_number,
            Prediction.status == "pending",
        )
    ).all()
    if not pending:
        return []

    actual_runs = db.scalar(
        select(func.coalesce(func.sum(Ball.total_runs), 0)).where(
            Ball.match_id == match_id,
            Ball.cycle == cycle,
            Ball.innings_number == innings_number,
            Ball.over_number == over_number,
        )
    )
    total_over_runs = int(actual_runs or 0)
    settled: list[dict[str, Any]] = []
    now = datetime.now(UTC)

    for pred in pending:
        actual_bucket, pts = score_prediction(pred.bucket, total_over_runs)
        pred.actual_runs = total_over_runs
        pred.actual_bucket = actual_bucket
        pred.points = pts
        pred.status = "scored"
        pred.updated_at = now
        settled.append(
            {
                "prediction_id": pred.id,
                "user_id": pred.user_id,
                "cycle": cycle,
                "innings": innings_number,
                "over": over_number,
                "predicted_bucket": pred.bucket,
                "actual_runs": total_over_runs,
                "actual_bucket": actual_bucket,
                "points": pts,
            }
        )
    return settled


def _score_range_bucket(total_runs: int, match_format: str) -> str:
    is_t20_like = match_format in {"T20", "T20_FRANCHISE", "WOMENS_T20", "YOUTH_T20"}
    if is_t20_like:
        if total_runs < 150:
            return "Under 150"
        if total_runs < 180:
            return "150–179"
        if total_runs < 210:
            return "180–209"
        return "210+"
    if total_runs < 220:
        return "Under 220"
    if total_runs < 280:
        return "220–279"
    if total_runs < 340:
        return "280–339"
    return "340+"


def settle_market_predictions(
    db: Session,
    *,
    match: Match,
    cycle: int,
    innings: Innings,
    ball_seq: int,
    batter_runs: int,
    wicket: bool,
    balls_per_over: int,
    innings_completed: bool,
    match_completed: bool,
) -> list[dict[str, Any]]:
    """Atomically settle pending AdvancedPrediction market rows inside the caller's tx."""
    pending = db.scalars(
        select(AdvancedPrediction).where(
            AdvancedPrediction.match_id == match.id,
            AdvancedPrediction.cycle == cycle,
            AdvancedPrediction.status == "pending",
        )
    ).all()
    if not pending:
        return []

    top_scorers: set[str] | None = None
    settled: list[dict[str, Any]] = []

    for pred in pending:
        actual: str | None = None
        max_points = 0

        if pred.market_type == "next_boundary":
            max_points = 10
            if ball_seq > pred.locked_at_seq and batter_runs in (4, 6):
                actual = "FOUR (4)" if batter_runs == 4 else "SIX (6)"
            elif match_completed or (innings_completed and pred.innings == innings.innings_number):
                actual = "No boundary"

        elif pred.market_type == "next_wicket":
            max_points = 15
            window_balls = 2 * balls_per_over
            legal_since = int(
                db.scalar(
                    select(func.count(Ball.id)).where(
                        Ball.match_id == match.id,
                        Ball.cycle == cycle,
                        Ball.innings_number == pred.innings,
                        Ball.seq > pred.locked_at_seq,
                        Ball.seq <= ball_seq,
                        Ball.is_legal.is_(True),
                    )
                )
                or 0
            )
            if (
                wicket
                and ball_seq > pred.locked_at_seq
                and innings.innings_number == pred.innings
                and legal_since <= window_balls
            ):
                actual = "Yes (≤ 2 overs)"
            elif (
                legal_since >= window_balls
                or match_completed
                or (innings_completed and pred.innings == innings.innings_number)
            ):
                actual = "No (> 2 overs)"

        elif pred.market_type == "score_range":
            max_points = 25
            if (innings_completed and pred.innings == innings.innings_number) or match_completed:
                actual = _score_range_bucket(innings.total_runs, match.format)

        elif pred.market_type == "match_winner":
            max_points = 20
            if match_completed:
                actual = match.winner_team if match.winner_team else "Tie / Draw"

        elif pred.market_type == "top_scorer":
            max_points = 30
            if match_completed:
                if top_scorers is None:
                    bat_rows = db.execute(
                        select(
                            Ball.striker,
                            func.coalesce(func.sum(Ball.batter_runs), 0).label("runs"),
                        )
                        .where(Ball.match_id == match.id, Ball.cycle == cycle)
                        .group_by(Ball.striker)
                    ).all()
                    if bat_rows:
                        max_r = max(int(r.runs or 0) for r in bat_rows)
                        top_scorers = {r.striker for r in bat_rows if int(r.runs or 0) == max_r}
                    else:
                        top_scorers = set()
                actual = ", ".join(sorted(top_scorers)) if top_scorers else "None"
                pred.actual_outcome = actual
                pred.points = max_points if pred.selection in top_scorers else 0
                pred.status = "scored"
                settled.append(
                    {
                        "prediction_id": pred.id,
                        "market_type": pred.market_type,
                        "actual_outcome": actual,
                        "points": pred.points,
                    }
                )
                continue

        if actual is None:
            continue

        pred.actual_outcome = actual
        pred.points = max_points if pred.selection == actual else 0
        pred.status = "scored"
        settled.append(
            {
                "prediction_id": pred.id,
                "market_type": pred.market_type,
                "actual_outcome": actual,
                "points": pred.points,
            }
        )

    return settled


def _lock_match_row(db: Session, match_id: str) -> Match | None:
    stmt = select(Match).where(Match.id == match_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def commit_delivery(
    db: Session,
    match_id: str,
    delivery: DeliveryInput,
    *,
    auto_rollover: bool = True,
) -> CommitBallResult:
    """Persist one ball + innings update + prediction settlement + outbox event in ONE transaction."""
    match = _lock_match_row(db, match_id)
    if match is None:
        raise ValueError(f"Match '{match_id}' not found")

    if match.status != "live":
        raise ValueError("Only the active live match can receive deliveries")

    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    innings = get_active_innings(db, match)
    snapshot = InningsSnapshot(
        total_runs=innings.total_runs,
        wickets=innings.wickets,
        legal_balls=innings.legal_balls,
        overs_per_innings=match.overs_per_innings,
        target=innings.target,
        balls_per_over=cfg.balls_per_over,
        max_legal_balls=innings.max_balls or cfg.effective_max_legal_balls,
        max_wickets=cfg.max_wickets,
        is_free_hit_next=bool(getattr(innings, "is_free_hit_next", False)),
        is_unlimited_overs=cfg.is_multi_day and innings.max_balls is None,
        format_config=cfg,
    )
    scored = apply_delivery(snapshot, delivery)

    # Monotonically increment sequence number across all cycles!
    next_seq = match.last_seq + 1
    match.last_seq = next_seq
    now = datetime.now(UTC)
    match.updated_at = now

    innings.total_runs = scored.new_total_runs
    innings.wickets = scored.new_wickets
    innings.legal_balls = scored.new_legal_balls
    innings.is_free_hit_next = scored.next_ball_free_hit
    innings.updated_at = now

    event_tag, image_url = _event_tag_and_image(
        scored.batter_runs, scored.extra_type, scored.wicket
    )
    striker_id = lookup_player_id(innings.batting_team, delivery.striker)
    non_striker_id = lookup_player_id(innings.batting_team, delivery.non_striker)
    bowler_id = lookup_player_id(innings.bowling_team, delivery.bowler)
    dismissed_id = (
        lookup_player_id(innings.batting_team, scored.dismissed_batter) if scored.wicket else None
    )

    ball = Ball(
        match_id=match.id,
        innings_id=innings.id,
        seq=next_seq,
        cycle=match.current_cycle,
        innings_number=innings.innings_number,
        over_number=scored.over_number,
        ball_number=scored.ball_number,
        batter_runs=scored.batter_runs,
        extras=scored.extras,
        penalty_runs=scored.penalty_runs,
        overthrows=scored.overthrows,
        total_runs=scored.total_runs,
        extra_type=scored.extra_type,
        is_legal=scored.is_legal,
        is_dead_ball=scored.is_dead_ball,
        is_free_hit=scored.is_free_hit,
        wicket=scored.wicket,
        wicket_type=scored.wicket_type,
        bowler_credited=scored.bowler_credited,
        fielder_id=delivery.fielder_id,
        fielder_name=delivery.fielder_name,
        review_outcome=delivery.review_outcome,
        dismissed_batter_id=dismissed_id,
        dismissed_batter=scored.dismissed_batter,
        striker_id=striker_id,
        striker=delivery.striker,
        non_striker_id=non_striker_id,
        non_striker=delivery.non_striker,
        bowler_id=bowler_id,
        bowler=delivery.bowler,
        phase=scored.phase,
        shot_zone=delivery.shot_zone,
        shot_angle=delivery.shot_angle,
        shot_distance=delivery.shot_distance,
        pitch_line=delivery.pitch_line,
        pitch_length=delivery.pitch_length,
        event_tag=event_tag,
        image_url=image_url,
        score_runs=scored.new_total_runs,
        score_wickets=scored.new_wickets,
        score_legal_balls=scored.new_legal_balls,
        score_target=innings.target,
        created_at=now,
    )
    db.add(ball)
    db.flush()

    event_payload = serialize_ball(
        ball,
        overs_per_innings=match.overs_per_innings,
        balls_per_over=cfg.balls_per_over,
        max_legal_balls=innings.max_balls or cfg.effective_max_legal_balls,
    )
    outbox_ids: list[str] = []

    ball_outbox = OutboxEvent(
        aggregate_id=match.id,
        event_type="ball",
        payload=event_payload,
        created_at=now,
    )
    db.add(ball_outbox)
    db.flush()
    outbox_ids.append(ball_outbox.id)

    settled_predictions: list[dict[str, Any]] = []
    if scored.over_completed or scored.innings_completed:
        settled_predictions = settle_over_predictions(
            db, match.id, match.current_cycle, innings.innings_number, scored.over_number
        )
        if settled_predictions:
            lb_outbox = OutboxEvent(
                aggregate_id=match.id,
                event_type="leaderboard_update",
                payload={
                    "type": "leaderboard_update",
                    "match_id": match.id,
                    "cycle": match.current_cycle,
                    "innings": innings.innings_number,
                    "over": scored.over_number,
                    "settled": settled_predictions,
                    "timestamp": now.isoformat(),
                },
                created_at=now,
            )
            db.add(lb_outbox)
            db.flush()
            outbox_ids.append(lb_outbox.id)

    completed_innings_id: str | None = None
    completed_innings_batting: str | None = None
    rolled_over = False
    active_cycle = match.current_cycle
    match_completed_now = False

    next_target_for_new_innings: int | None = None
    next_batting_team = innings.bowling_team
    next_bowling_team = innings.batting_team

    if scored.innings_completed:
        innings.status = "completed"
        completed_innings_id = innings.id
        completed_innings_batting = innings.batting_team

        if cfg.is_multi_day:
            if match.current_innings in {1, 2}:
                next_target_for_new_innings = None
            elif match.current_innings == 3:
                cycle_innings = db.scalars(
                    select(Innings).where(
                        Innings.match_id == match.id,
                        Innings.cycle == active_cycle,
                    )
                ).all()
                team_totals: dict[str, int] = {}
                for inn in cycle_innings:
                    team_totals[inn.batting_team] = (
                        team_totals.get(inn.batting_team, 0) + inn.total_runs
                    )
                bat_total = team_totals.get(innings.batting_team, 0)
                bowl_total = team_totals.get(innings.bowling_team, 0)
                if bat_total < bowl_total:
                    match_completed_now = True
                    margin = bowl_total - bat_total
                    match.winner_team = innings.bowling_team
                    match.result_type = "innings_and_runs"
                    match.result_text = (
                        f"{innings.bowling_team} won by an innings and {margin} run(s)"
                    )
                else:
                    next_target_for_new_innings = (bat_total - bowl_total) + 1
            else:
                match_completed_now = True
                if innings.target is not None:
                    if innings.total_runs >= innings.target:
                        wkt_left = cfg.max_wickets - innings.wickets
                        match.winner_team = innings.batting_team
                        match.result_type = "wickets"
                        match.result_text = f"{innings.batting_team} won by {wkt_left} wicket(s)"
                    elif innings.total_runs == innings.target - 1:
                        match.winner_team = None
                        match.result_type = "tie"
                        match.result_text = "Match tied"
                    else:
                        margin = (innings.target - 1) - innings.total_runs
                        match.winner_team = innings.bowling_team
                        match.result_type = "runs"
                        match.result_text = f"{innings.bowling_team} won by {margin} run(s)"
        elif match.current_innings == 1:
            next_target_for_new_innings = innings.total_runs + 1
        elif match.current_innings >= 2:
            match_completed_now = True
            if innings.target is not None:
                if innings.total_runs >= innings.target:
                    wkt_left = cfg.max_wickets - innings.wickets
                    match.winner_team = innings.batting_team
                    match.result_type = "wickets"
                    match.result_text = f"{innings.batting_team} won by {wkt_left} wicket(s)"
                elif innings.total_runs == innings.target - 1:
                    match.winner_team = None
                    match.result_type = "tie"
                    match.result_text = "Match tied"
                else:
                    margin = (innings.target - 1) - innings.total_runs
                    match.winner_team = innings.bowling_team
                    match.result_type = "runs"
                    match.result_text = f"{innings.bowling_team} won by {margin} run(s)"

        if match_completed_now:
            pom_id, pom_name = compute_player_of_match(db, match.id, active_cycle)
            match.player_of_match_id = pom_id
            match.player_of_match_name = pom_name

    settle_market_predictions(
        db,
        match=match,
        cycle=active_cycle,
        innings=innings,
        ball_seq=ball.seq,
        batter_runs=scored.batter_runs,
        wicket=scored.wicket,
        balls_per_over=cfg.balls_per_over,
        innings_completed=scored.innings_completed,
        match_completed=match_completed_now,
    )

    if scored.innings_completed:
        if not match_completed_now and (auto_rollover or cfg.is_multi_day):
            match.current_innings += 1
            next_innings = Innings(
                match_id=match.id,
                cycle=match.current_cycle,
                innings_number=match.current_innings,
                batting_team=next_batting_team,
                bowling_team=next_bowling_team,
                total_runs=0,
                wickets=0,
                legal_balls=0,
                target=next_target_for_new_innings,
                status="in_progress",
            )
            db.add(next_innings)
            db.flush()

            status_outbox = OutboxEvent(
                aggregate_id=match.id,
                event_type="match_status",
                payload={
                    "type": "match_status",
                    "match_id": match.id,
                    "cycle": match.current_cycle,
                    "innings": match.current_innings,
                    "batting_team": next_innings.batting_team,
                    "bowling_team": next_innings.bowling_team,
                    "target": next_innings.target,
                    "rolled_over": False,
                    "timestamp": now.isoformat(),
                },
                created_at=now,
            )
            db.add(status_outbox)
            db.flush()
            outbox_ids.append(status_outbox.id)
        elif match_completed_now and auto_rollover:
            # Start a fresh cycle forever respecting toss order while NEVER resetting seq!
            match.current_cycle += 1
            match.current_innings = 1
            rolled_over = True
            _prune_old_rollover_cycles(db, match.id, match.current_cycle - 1, now)
            bat_first, bowl_first = first_innings_teams(match)
            next_innings = Innings(
                match_id=match.id,
                cycle=match.current_cycle,
                innings_number=1,
                batting_team=bat_first,
                bowling_team=bowl_first,
                total_runs=0,
                wickets=0,
                legal_balls=0,
                target=None,
                status="in_progress",
            )
            db.add(next_innings)
            db.flush()

            status_outbox = OutboxEvent(
                aggregate_id=match.id,
                event_type="match_status",
                payload={
                    "type": "match_status",
                    "match_id": match.id,
                    "cycle": match.current_cycle,
                    "innings": match.current_innings,
                    "batting_team": next_innings.batting_team,
                    "bowling_team": next_innings.bowling_team,
                    "target": next_innings.target,
                    "rolled_over": rolled_over,
                    "timestamp": now.isoformat(),
                },
                created_at=now,
            )
            db.add(status_outbox)
            db.flush()
            outbox_ids.append(status_outbox.id)
        elif match_completed_now:
            match.status = "completed"

    db.commit()

    return CommitBallResult(
        ball_event=event_payload,
        ball_id=ball.id,
        match_id=match.id,
        cycle=event_payload["cycle"],
        innings_number=event_payload["innings"],
        over_completed=scored.over_completed,
        innings_completed=scored.innings_completed,
        completed_innings_id=completed_innings_id,
        completed_innings_batting_team=completed_innings_batting,
        match_cycle_rolled_over=rolled_over,
        settled_predictions=settled_predictions,
        outbox_ids=outbox_ids,
    )


def get_previous_over_summary(
    db: Session,
    match_id: str,
    cycle: int,
    innings_number: int,
    legal_balls: int,
    balls_per_over: int = 6,
) -> dict[str, Any] | None:
    completed_overs = legal_balls // balls_per_over
    if completed_overs < 1:
        return None
    target_over = completed_overs
    balls = db.scalars(
        select(Ball)
        .where(
            Ball.match_id == match_id,
            Ball.cycle == cycle,
            Ball.innings_number == innings_number,
            Ball.over_number == target_over,
        )
        .order_by(Ball.seq.asc())
    ).all()
    if not balls:
        return None
    total_runs = sum(b.total_runs for b in balls)
    wickets = sum(1 for b in balls if b.wicket)
    tokens: list[str] = []
    for b in balls:
        if b.wicket:
            tokens.append("W")
        elif b.extra_type == "wide":
            tokens.append(f"{b.extras}Wd")
        elif b.extra_type == "no_ball":
            tokens.append(f"{b.total_runs}Nb")
        elif b.extra_type == "bye":
            tokens.append(f"{b.extras}B")
        elif b.extra_type == "leg_bye":
            tokens.append(f"{b.extras}Lb")
        else:
            tokens.append(str(b.batter_runs))
    return {
        "over": target_over,
        "runs": total_runs,
        "wickets": wickets,
        "bowler": balls[0].bowler,
        "balls": tokens,
    }


def serialize_match(db: Session, match: Match) -> dict[str, Any]:
    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    bpo = cfg.balls_per_over
    innings = get_active_innings(db, match)
    max_balls = innings.max_balls or cfg.effective_max_legal_balls
    runs_required, req_rr = calculate_required_run_rate(
        innings.target,
        innings.total_runs,
        innings.legal_balls,
        match.overs_per_innings if max_balls is not None else None,
        balls_per_over=bpo,
        max_legal_balls=max_balls,
    )
    curr_over = current_over_number(innings.legal_balls, bpo)
    over_started = (
        db.scalar(
            select(func.count(Ball.id)).where(
                Ball.match_id == match.id,
                Ball.cycle == match.current_cycle,
                Ball.innings_number == match.current_innings,
                Ball.over_number == curr_over,
            )
        )
        or 0
    ) > 0
    next_predictable_over = curr_over + 1 if over_started else curr_over
    if cfg.maximum_overs is not None and next_predictable_over > match.overs_per_innings:
        next_predictable_over = match.overs_per_innings

    prev_over = get_previous_over_summary(
        db,
        match.id,
        match.current_cycle,
        match.current_innings,
        innings.legal_balls,
        balls_per_over=bpo,
    )
    cycle_innings = db.scalars(
        select(Innings)
        .where(Innings.match_id == match.id, Innings.cycle == match.current_cycle)
        .order_by(Innings.innings_number.asc())
    ).all()
    innings_scores = [
        {
            "innings_number": inn_row.innings_number,
            "innings_type": getattr(inn_row, "innings_type", "regular"),
            "batting_team": inn_row.batting_team,
            "bowling_team": inn_row.bowling_team,
            "runs": inn_row.total_runs,
            "wickets": inn_row.wickets,
            "overs": format_overs(inn_row.legal_balls, bpo),
            "legal_balls": inn_row.legal_balls,
            "run_rate": calculate_run_rate(inn_row.total_runs, inn_row.legal_balls, bpo),
            "target": inn_row.target,
            "is_declared": bool(getattr(inn_row, "is_declared", False)),
            "is_forfeited": bool(getattr(inn_row, "is_forfeited", False)),
            "is_follow_on": bool(getattr(inn_row, "is_follow_on", False)),
            "status": inn_row.status,
        }
        for inn_row in cycle_innings
    ]

    # Compute lead/deficit for multi-day Test matches
    lead_deficit_text: str | None = None
    if cfg.is_multi_day and cycle_innings:
        totals: dict[str, int] = {match.team_a: 0, match.team_b: 0}
        for ir in cycle_innings:
            totals[ir.batting_team] = totals.get(ir.batting_team, 0) + ir.total_runs
        bat_t = innings.batting_team
        bowl_t = innings.bowling_team
        diff = totals.get(bat_t, 0) - totals.get(bowl_t, 0)
        if diff > 0:
            lead_deficit_text = f"{bat_t} lead by {diff} runs"
        elif diff < 0:
            lead_deficit_text = f"{bat_t} trail by {abs(diff)} runs"
        elif len(cycle_innings) >= 2:
            lead_deficit_text = "Scores level"

    balls_remaining = max(0, max_balls - innings.legal_balls) if max_balls is not None else None
    updated_at = match.updated_at
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=UTC)

    return {
        "id": match.id,
        "name": match.name,
        "competition_id": getattr(match, "competition_id", None),
        "series_name": match.series_name,
        "match_number": getattr(match, "match_number", None),
        "match_date": getattr(match, "match_date", None),
        "venue": match.venue,
        "format": match.format,
        "category": getattr(match, "category", cfg.category),
        "data_source": getattr(match, "data_source", "demo_simulation"),
        "balls_per_over": bpo,
        "max_legal_balls": max_balls,
        "max_days": getattr(match, "max_days", cfg.maximum_match_days),
        "current_day": getattr(match, "current_day", 1),
        "current_session": getattr(match, "current_session", 1),
        "follow_on_enforced": bool(getattr(match, "follow_on_enforced", False)),
        "dls_applied": bool(getattr(match, "dls_applied", False)),
        "revised_target": getattr(match, "revised_target", None),
        "revised_overs": getattr(match, "revised_overs", None),
        "super_over_count": int(getattr(match, "super_over_count", 0) or 0),
        "weather_note": getattr(match, "weather_note", None),
        "lead_deficit_text": lead_deficit_text,
        "format_config": cfg.to_dict(),
        "team_a": match.team_a,
        "team_b": match.team_b,
        "toss_winner": match.toss_winner,
        "toss_decision": match.toss_decision,
        "winner_team": getattr(match, "winner_team", None),
        "result_type": getattr(match, "result_type", None),
        "result_text": match.result_text,
        "player_of_match_id": match.player_of_match_id,
        "player_of_match_name": match.player_of_match_name,
        "batting_team": innings.batting_team,
        "bowling_team": innings.bowling_team,
        "status": match.status,
        "current_innings": match.current_innings,
        "current_cycle": match.current_cycle,
        "overs_per_innings": match.overs_per_innings,
        "current_over": curr_over,
        "next_predictable_over": next_predictable_over,
        "last_seq": match.last_seq,
        "score": {
            "runs": innings.total_runs,
            "wickets": innings.wickets,
            "overs": format_overs(innings.legal_balls, bpo),
            "legal_balls": innings.legal_balls,
            "run_rate": calculate_run_rate(innings.total_runs, innings.legal_balls, bpo),
            "target": innings.target,
            "runs_required": runs_required,
            "required_run_rate": req_rr,
            "balls_remaining": balls_remaining if innings.target is not None else None,
        },
        "innings_scores": innings_scores,
        "previous_over_summary": prev_over,
        "updated_at": updated_at.isoformat(),
    }


def get_balls_since(
    db: Session,
    match_id: str,
    since: int,
    limit: int | None = 2000,
    cycle: int | None = None,
) -> list[dict[str, Any]]:
    match = db.get(Match, match_id)
    if match is None:
        return []
    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    stmt = (
        select(Ball, AICommentary.commentary, AICommentary.provider)
        .outerjoin(AICommentary, AICommentary.ball_id == Ball.id)
        .where(Ball.match_id == match_id, Ball.seq > since)
    )
    if cycle is not None:
        stmt = stmt.where(Ball.cycle == cycle)
    stmt = stmt.order_by(Ball.seq.asc())
    if limit is not None:
        stmt = stmt.limit(limit)
    rows = db.execute(stmt).all()
    return [
        serialize_ball(
            ball,
            overs_per_innings=match.overs_per_innings,
            commentary=comm,
            commentary_provider=prov,
            balls_per_over=cfg.balls_per_over,
            max_legal_balls=cfg.effective_max_legal_balls,
        )
        for ball, comm, prov in rows
    ]


def get_recent_balls(db: Session, match_id: str, limit: int = 20) -> list[dict[str, Any]]:
    match = db.get(Match, match_id)
    if match is None:
        return []
    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    rows = db.execute(
        select(Ball, AICommentary.commentary, AICommentary.provider)
        .outerjoin(AICommentary, AICommentary.ball_id == Ball.id)
        .where(Ball.match_id == match_id, Ball.cycle == match.current_cycle)
        .order_by(Ball.seq.desc())
        .limit(limit)
    ).all()
    result = [
        serialize_ball(
            ball,
            overs_per_innings=match.overs_per_innings,
            commentary=comm,
            commentary_provider=prov,
            balls_per_over=cfg.balls_per_over,
            max_legal_balls=cfg.effective_max_legal_balls,
        )
        for ball, comm, prov in rows
    ]
    result.reverse()
    return result


def compute_scorecard(db: Session, match_id: str, cycle: int | None = None) -> dict[str, Any]:
    """Compute complete batting, bowling, extras, maidens, and fall-of-wickets strictly from ball rows."""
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

    team_totals: dict[str, int] = {match.team_a: 0, match.team_b: 0}
    for ir in innings_rows:
        team_totals[ir.batting_team] = team_totals.get(ir.batting_team, 0) + ir.total_runs

    innings_cards: list[dict[str, Any]] = []
    for inn in innings_rows:
        balls = db.scalars(
            select(Ball).where(Ball.innings_id == inn.id).order_by(Ball.seq.asc())
        ).all()

        batters: dict[str, dict[str, Any]] = {}
        bowlers: dict[str, dict[str, Any]] = {}
        bowler_over_runs: dict[tuple[str, int], list[int]] = {}
        extras = {"wide": 0, "no_ball": 0, "bye": 0, "leg_bye": 0, "penalty": 0, "total": 0}
        fow: list[dict[str, Any]] = []
        fours = 0
        sixes = 0

        for b in balls:
            st = batters.setdefault(
                b.striker,
                {
                    "name": b.striker,
                    "runs": 0,
                    "balls": 0,
                    "fours": 0,
                    "sixes": 0,
                    "dismissed": False,
                    "wicket_type": None,
                    "dismissal_text": None,
                },
            )
            st["runs"] += b.batter_runs
            if b.extra_type != "wide" and not getattr(b, "is_dead_ball", False):
                st["balls"] += 1
            if b.batter_runs == 4:
                st["fours"] += 1
                fours += 1
            elif b.batter_runs == 6:
                st["sixes"] += 1
                sixes += 1

            if b.extra_type in extras:
                extras[b.extra_type] += b.extras
                extras["total"] += b.extras
            pen = int(getattr(b, "penalty_runs", 0) or 0)
            if pen > 0:
                extras["penalty"] += pen
                extras["total"] += pen

            bw = bowlers.setdefault(
                b.bowler,
                {
                    "name": b.bowler,
                    "legal_balls": 0,
                    "runs_conceded": 0,
                    "wickets": 0,
                    "wides": 0,
                    "no_balls": 0,
                    "dots": 0,
                    "maidens": 0,
                },
            )
            if b.is_legal:
                bw["legal_balls"] += 1
                if b.total_runs == 0 and not b.wicket:
                    bw["dots"] += 1
            # Byes, leg-byes, and penalty runs are NOT charged to the bowler
            charged = b.extra_type not in {"bye", "leg_bye", "penalty"}
            if charged:
                bw["runs_conceded"] += b.total_runs
                ov_key = (b.bowler, b.over_number)
                ov_acc = bowler_over_runs.setdefault(ov_key, [0, 0])
                if b.is_legal:
                    ov_acc[0] += 1
                ov_acc[1] += b.total_runs
            elif b.is_legal:
                ov_key = (b.bowler, b.over_number)
                ov_acc = bowler_over_runs.setdefault(ov_key, [0, 0])
                ov_acc[0] += 1

            if b.extra_type == "wide":
                bw["wides"] += 1
            elif b.extra_type == "no_ball":
                bw["no_balls"] += 1
            if b.wicket:
                wt = b.wicket_type or "out"
                bowler_cred = bool(getattr(b, "bowler_credited", True)) and wt not in {
                    "run_out",
                    "retired_hurt",
                    "retired_out",
                    "timed_out",
                    "obstructing_field",
                    "hit_ball_twice",
                    "handled_ball",
                }
                if bowler_cred:
                    bw["wickets"] += 1
                dismissed_name = b.dismissed_batter or b.striker
                d_info = DismissalInfo(
                    dismissal_type=wt,
                    dismissed_batter=dismissed_name,
                    bowler_credited=bowler_cred,
                    counts_as_wicket=(wt != "retired_hurt"),
                    fielder_name=getattr(b, "fielder_name", None),
                    review_outcome=getattr(b, "review_outcome", None),
                )
                d_entry = batters.setdefault(
                    dismissed_name,
                    {
                        "name": dismissed_name,
                        "runs": 0,
                        "balls": 0,
                        "fours": 0,
                        "sixes": 0,
                        "dismissed": wt != "retired_hurt",
                        "wicket_type": wt,
                        "dismissal_text": d_info.format_text(b.bowler),
                    },
                )
                d_entry["dismissed"] = wt != "retired_hurt"
                d_entry["wicket_type"] = wt
                d_entry["dismissal_text"] = d_info.format_text(b.bowler)
                if wt != "retired_hurt":
                    fow.append(
                        {
                            "wicket_number": b.score_wickets,
                            "batter": dismissed_name,
                            "score": b.score_runs,
                            "overs": format_overs(b.score_legal_balls, bpo),
                            "wicket_type": wt,
                            "dismissal_text": d_info.format_text(b.bowler),
                            "bowler": b.bowler,
                        }
                    )

        # Count maidens (complete legal over with 0 bowler-charged runs)
        for (bw_name, _ov), (legal_cnt, runs_chg) in bowler_over_runs.items():
            if legal_cnt >= bpo and runs_chg == 0:
                bowlers[bw_name]["maidens"] += 1

        batting_list = []
        for entry in batters.values():
            sr = round((entry["runs"] / entry["balls"]) * 100, 1) if entry["balls"] > 0 else 0.0
            batting_list.append({**entry, "strike_rate": sr})

        bowling_list = []
        for entry in bowlers.values():
            econ = (
                round(entry["runs_conceded"] / (entry["legal_balls"] / bpo), 2)
                if entry["legal_balls"] > 0
                else 0.0
            )
            bowling_list.append(
                {
                    **entry,
                    "overs": format_overs(entry["legal_balls"], bpo),
                    "economy": econ,
                }
            )

        summary_row = db.scalar(
            select(InningsSummary).where(
                InningsSummary.match_id == match_id,
                InningsSummary.cycle == target_cycle,
                InningsSummary.innings_number == inn.innings_number,
            )
        )

        # Build per-over Manhattan & Worm series + live partnership + dot count directly from balls
        over_buckets: dict[int, dict[str, Any]] = {}
        dot_balls = 0
        last_wkt_idx = -1
        for idx, b in enumerate(balls):
            if b.is_legal and b.total_runs == 0 and not b.wicket:
                dot_balls += 1
            if b.wicket:
                last_wkt_idx = idx
            ob = over_buckets.setdefault(
                b.over_number,
                {
                    "over": b.over_number,
                    "runs": 0,
                    "wickets": 0,
                    "bowler": b.bowler,
                    "balls": [],
                    "cumulative_runs": 0,
                },
            )
            ob["runs"] += b.total_runs
            if b.wicket:
                ob["wickets"] += 1
            ob["cumulative_runs"] = b.score_runs
            ob["balls"].append(
                "W"
                if b.wicket
                else f"{b.extras}Wd"
                if b.extra_type == "wide"
                else f"{b.total_runs}Nb"
                if b.extra_type == "no_ball"
                else str(b.total_runs)
            )
        overs_series = [over_buckets[k] for k in sorted(over_buckets)]

        # Unbroken current partnership (since last wicket ball)
        stand_balls = balls[last_wkt_idx + 1 :]
        stand_runs = sum(b.total_runs for b in stand_balls)
        stand_legal = sum(1 for b in stand_balls if b.is_legal)
        stand_contrib: dict[str, list[int]] = {}
        for b in stand_balls:
            c = stand_contrib.setdefault(b.striker, [0, 0])
            c[0] += b.batter_runs
            if b.extra_type != "wide":
                c[1] += 1
        stand_extras = sum(b.extras for b in stand_balls)
        partnership = (
            {
                "runs": stand_runs,
                "balls": stand_legal,
                "extras": stand_extras,
                "batters": [
                    {"name": name, "runs": vals[0], "balls": vals[1]}
                    for name, vals in stand_contrib.items()
                ][:2],
            }
            if stand_balls
            else None
        )

        wp = compute_format_win_probability(
            format_config=cfg,
            innings_number=inn.innings_number,
            total_runs=inn.total_runs,
            wickets=inn.wickets,
            legal_balls=inn.legal_balls,
            target=inn.target,
            batting_team_total=team_totals.get(inn.batting_team, inn.total_runs),
            bowling_team_total=team_totals.get(inn.bowling_team, 0),
            current_day=getattr(match, "current_day", 1) or 1,
        )
        bat_win_pct, bowl_win_pct = wp["batting_pct"], wp["bowling_pct"]
        projected = (
            compute_projected_score(
                inn.total_runs,
                inn.wickets,
                inn.legal_balls,
                match.overs_per_innings,
                balls_per_over=bpo,
            )
            if (not cfg.is_multi_day and inn.innings_number == 1 and inn.status == "in_progress")
            else None
        )

        # Did not bat list from roster minus batters who appeared in this innings
        batted_names = set(batters.keys())
        full_squad = get_roster(inn.batting_team)["batters"]
        did_not_bat = [name for name in full_squad if name not in batted_names]

        # Format-aware first powerplay summary
        pp_end = cfg.powerplay_rules[0].end_over if cfg.powerplay_rules else 6
        pp_balls = [b for b in balls if b.over_number <= pp_end] if not cfg.is_multi_day else []
        powerplay = (
            {
                "name": cfg.powerplay_rules[0].name if cfg.powerplay_rules else "Powerplay",
                "runs": sum(b.total_runs for b in pp_balls),
                "wickets": sum(1 for b in pp_balls if b.wicket),
                "overs": format_overs(sum(1 for b in pp_balls if b.is_legal), bpo),
            }
            if pp_balls
            else None
        )

        runs_required, req_rr = calculate_required_run_rate(
            inn.target,
            inn.total_runs,
            inn.legal_balls,
            match.overs_per_innings if (inn.max_balls or cfg.effective_max_legal_balls) else None,
            balls_per_over=bpo,
            max_legal_balls=inn.max_balls or cfg.effective_max_legal_balls,
        )
        innings_cards.append(
            {
                "innings_number": inn.innings_number,
                "innings_type": getattr(inn, "innings_type", "regular"),
                "batting_team": inn.batting_team,
                "bowling_team": inn.bowling_team,
                "status": inn.status,
                "is_declared": bool(getattr(inn, "is_declared", False)),
                "is_forfeited": bool(getattr(inn, "is_forfeited", False)),
                "is_follow_on": bool(getattr(inn, "is_follow_on", False)),
                "total_runs": inn.total_runs,
                "wickets": inn.wickets,
                "legal_balls": inn.legal_balls,
                "overs": format_overs(inn.legal_balls, bpo),
                "run_rate": calculate_run_rate(inn.total_runs, inn.legal_balls, bpo),
                "target": inn.target,
                "runs_required": runs_required,
                "required_run_rate": req_rr,
                "projected_score": projected,
                "win_probability": {
                    "batting_team": inn.batting_team,
                    "batting_pct": bat_win_pct,
                    "bowling_team": inn.bowling_team,
                    "bowling_pct": bowl_win_pct,
                    "draw_pct": wp.get("draw_pct", 0),
                    "model": wp.get("model"),
                    "is_estimate": True,
                },
                "dot_balls": dot_balls,
                "fours": fours,
                "sixes": sixes,
                "extras": extras,
                "powerplay": powerplay,
                "did_not_bat": did_not_bat,
                "partnership": partnership,
                "overs_series": overs_series,
                "batting": batting_list,
                "bowling": bowling_list,
                "fall_of_wickets": fow,
                "summary": (
                    {
                        "headline": summary_row.headline,
                        "highlights": summary_row.highlights,
                        "top_scorer_name": summary_row.top_scorer_name,
                        "top_scorer_runs": summary_row.top_scorer_runs,
                        "top_scorer_balls": summary_row.top_scorer_balls,
                        "top_bowler_name": summary_row.top_bowler_name,
                        "top_bowler_wickets": summary_row.top_bowler_wickets,
                        "top_bowler_runs": summary_row.top_bowler_runs,
                        "player_of_innings_name": summary_row.player_of_innings_name,
                        "hero_image_url": summary_row.hero_image_url,
                        "provider": summary_row.provider,
                    }
                    if summary_row
                    else None
                ),
            }
        )

    return {
        "match_id": match.id,
        "name": match.name,
        "cycle": target_cycle,
        "status": match.status,
        "current_innings": match.current_innings,
        "last_seq": match.last_seq,
        "innings": innings_cards,
    }
