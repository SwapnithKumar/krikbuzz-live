"""Realistic continuous T20 demo match simulator with leader-lease coordination."""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Any

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import session_scope
from app.models import Match
from app.realtime.infra import RealtimeInfra
from app.services.formats import get_format_config
from app.services.match_engine import (
    CommitBallResult,
    commit_delivery,
    derive_crease_state,
    get_active_innings,
)
from app.services.scoring import DeliveryInput
from app.workers.ai_worker import AIWorker
from app.workers.outbox import OutboxPublisher

logger = logging.getLogger(__name__)

_WICKET_TYPES = ("caught", "bowled", "lbw", "caught_behind", "run_out")


def generate_realistic_delivery(
    striker: str,
    non_striker: str,
    bowler: str,
    *,
    rng: random.Random | None = None,
    phase: str = "middle",
) -> DeliveryInput:
    """Controlled randomness weighted by T20 match phase (powerplay/middle/death)."""
    r = (rng or random).random()

    # Extras (~6% combined)
    if r < 0.032:
        return DeliveryInput(
            batter_runs=0,
            extras=1,
            extra_type="wide",
            striker=striker,
            non_striker=non_striker,
            bowler=bowler,
        )
    if r < 0.044:
        nb_runs = (rng or random).choice([0, 1, 4])
        return DeliveryInput(
            batter_runs=nb_runs,
            extras=1,
            extra_type="no_ball",
            striker=striker,
            non_striker=non_striker,
            bowler=bowler,
        )
    if r < 0.052:
        return DeliveryInput(
            batter_runs=0,
            extras=1,
            extra_type="leg_bye",
            striker=striker,
            non_striker=non_striker,
            bowler=bowler,
        )
    if r < 0.057:
        return DeliveryInput(
            batter_runs=0,
            extras=1,
            extra_type="bye",
            striker=striker,
            non_striker=non_striker,
            bowler=bowler,
        )

    # Legal deliveries
    roll = (rng or random).random()
    if phase == "death":
        # Higher scoring and slightly higher wicket chance in overs 16-20
        if roll < 0.075:
            wt = (rng or random).choice(_WICKET_TYPES)
            return DeliveryInput(
                wicket=True, wicket_type=wt, striker=striker, non_striker=non_striker, bowler=bowler
            )
        if roll < 0.25:
            return DeliveryInput(
                batter_runs=0, striker=striker, non_striker=non_striker, bowler=bowler
            )
        if roll < 0.56:
            return DeliveryInput(
                batter_runs=1, striker=striker, non_striker=non_striker, bowler=bowler
            )
        if roll < 0.72:
            return DeliveryInput(
                batter_runs=2, striker=striker, non_striker=non_striker, bowler=bowler
            )
        if roll < 0.87:
            return DeliveryInput(
                batter_runs=4, striker=striker, non_striker=non_striker, bowler=bowler
            )
        return DeliveryInput(batter_runs=6, striker=striker, non_striker=non_striker, bowler=bowler)

    # Standard powerplay / middle overs distribution
    if roll < 0.055:
        wt = (rng or random).choice(_WICKET_TYPES)
        return DeliveryInput(
            wicket=True, wicket_type=wt, striker=striker, non_striker=non_striker, bowler=bowler
        )
    if roll < 0.34:
        return DeliveryInput(batter_runs=0, striker=striker, non_striker=non_striker, bowler=bowler)
    if roll < 0.68:
        return DeliveryInput(batter_runs=1, striker=striker, non_striker=non_striker, bowler=bowler)
    if roll < 0.81:
        return DeliveryInput(batter_runs=2, striker=striker, non_striker=non_striker, bowler=bowler)
    if roll < 0.825:
        return DeliveryInput(batter_runs=3, striker=striker, non_striker=non_striker, bowler=bowler)
    if roll < 0.945:
        return DeliveryInput(batter_runs=4, striker=striker, non_striker=non_striker, bowler=bowler)
    return DeliveryInput(batter_runs=6, striker=striker, non_striker=non_striker, bowler=bowler)


def simulate_step(
    match_id: str,
    *,
    override: DeliveryInput | None = None,
    rng: random.Random | None = None,
) -> CommitBallResult:
    with session_scope() as db:
        stmt = select(Match).where(Match.id == match_id)
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()
        match = db.scalar(stmt)
        if match is None:
            raise ValueError(f"Match '{match_id}' not found")
        innings = get_active_innings(db, match)
        striker, non_striker, bowler = derive_crease_state(db, match, innings)
        cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
        over_idx = innings.legal_balls // cfg.balls_per_over
        total_overs = (
            cfg.effective_max_legal_balls // cfg.balls_per_over
            if cfg.effective_max_legal_balls is not None
            else (match.overs_per_innings or 20)
        )
        pp_end = max(1, min(6, total_overs // 3))
        death_start = max(pp_end, total_overs - 5) if not cfg.is_multi_day else total_overs + 1
        if over_idx < pp_end:
            phase = "powerplay"
        elif over_idx >= death_start:
            phase = "death"
        else:
            phase = "middle"

        if override is not None:
            delivery = DeliveryInput(
                batter_runs=override.batter_runs,
                extras=override.extras,
                extra_type=override.extra_type,
                wicket=override.wicket,
                wicket_type=override.wicket_type,
                striker=striker,
                non_striker=non_striker,
                bowler=bowler,
            )
        else:
            delivery = generate_realistic_delivery(
                striker, non_striker, bowler, rng=rng, phase=phase
            )

        return commit_delivery(db, match_id, delivery, auto_rollover=True)


class MatchSimulator:
    def __init__(
        self,
        match_id: str,
        infra: RealtimeInfra,
        outbox: OutboxPublisher,
        ai_worker: AIWorker,
        interval_seconds: float | None = None,
    ) -> None:
        settings = get_settings()
        self.match_id = match_id
        self.infra = infra
        self.outbox = outbox
        self.ai_worker = ai_worker
        self.interval = (
            interval_seconds
            if interval_seconds is not None
            else settings.simulator_ball_interval_seconds
        )
        self._task: asyncio.Task[None] | None = None
        self._lock_key = f"lock:simulator:{match_id}"

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name=f"simulator-{self.match_id}")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        await self.infra.release_lease(self._lock_key)

    async def trigger_once(self, override: DeliveryInput | None = None) -> dict[str, Any]:
        """Generate one delivery synchronously in DB and kick async outbox + AI commentary."""
        result = await asyncio.to_thread(simulate_step, self.match_id, override=override)
        # Immediately push committed outbox event for minimal sub-second latency
        await self.outbox.flush_pending()
        self.ai_worker.enqueue_commentary(result.ball_id, result.ball_event)
        if result.innings_completed:
            self.ai_worker.enqueue_innings_summary(
                result.match_id, result.cycle, result.innings_number
            )
        return result.ball_event

    async def _run(self) -> None:
        logger.info(
            "Starting demo match simulator",
            extra={"fields": {"match_id": self.match_id, "interval_s": self.interval}},
        )
        while True:
            try:
                has_lease = await self.infra.try_acquire_lease(
                    self._lock_key, ttl_seconds=max(8, int(self.interval * 4))
                )
                if has_lease:
                    await self.trigger_once()
                await asyncio.sleep(self.interval)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Simulator tick error; retrying next interval")
                await asyncio.sleep(self.interval)
