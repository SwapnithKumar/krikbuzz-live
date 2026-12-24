"""Async background AI worker for per-ball commentary and G2 innings summaries."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import session_scope
from app.models import AICommentary, InningsSummary, OutboxEvent
from app.services.ai.commentary import generate_ball_commentary, generate_innings_summary
from app.services.ai.gemini import GeminiClient
from app.services.match_engine import compute_scorecard
from app.workers.outbox import OutboxPublisher

logger = logging.getLogger(__name__)


class AIWorker:
    """Bounded async task queue ensuring AI calls NEVER block core scoring or live WS fan-out."""

    def __init__(self, gemini: GeminiClient, outbox: OutboxPublisher, max_queue: int = 200) -> None:
        self.gemini = gemini
        self.outbox = outbox
        self._queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=max_queue)
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="ai-commentary-worker")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    def enqueue_commentary(self, ball_id: str, ball_event: dict[str, Any]) -> None:
        try:
            self._queue.put_nowait(
                {"kind": "commentary", "ball_id": ball_id, "ball_event": ball_event}
            )
        except asyncio.QueueFull:
            logger.warning("AI commentary queue full; dropping job without affecting live feed")

    def enqueue_innings_summary(self, match_id: str, cycle: int, innings_number: int) -> None:
        try:
            self._queue.put_nowait(
                {
                    "kind": "innings_summary",
                    "match_id": match_id,
                    "cycle": cycle,
                    "innings_number": innings_number,
                }
            )
        except asyncio.QueueFull:
            logger.warning("AI summary queue full; dropping job")

    async def process_job(self, job: dict[str, Any]) -> None:
        kind = job.get("kind")
        if kind == "commentary":
            await self._handle_commentary(job["ball_id"], job["ball_event"])
        elif kind == "innings_summary":
            await self._handle_innings_summary(
                job["match_id"], int(job["cycle"]), int(job["innings_number"])
            )

    async def _handle_commentary(self, ball_id: str, ball_event: dict[str, Any]) -> None:
        # Per-ball LLM commentary can be toggled via AI_BALL_COMMENTARY_ENABLED;
        # when disabled or backlogged, use instant deterministic grounded commentary.
        force_det = not get_settings().ai_ball_commentary_enabled or self._queue.qsize() > 2
        text, provider = await generate_ball_commentary(
            ball_event, self.gemini, force_deterministic=force_det
        )
        now = datetime.now(UTC)
        match_id = str(ball_event["match_id"])
        ball_seq = int(ball_event["seq"])

        payload = {
            "type": "commentary",
            "match_id": match_id,
            "ball_id": ball_id,
            "ball_seq": ball_seq,
            "over": ball_event["over"],
            "ball": ball_event["ball"],
            "commentary": text,
            "provider": provider,
            "timestamp": now.isoformat(),
        }

        def _persist_commentary() -> None:
            with session_scope() as db:
                existing = db.scalar(select(AICommentary).where(AICommentary.ball_id == ball_id))
                if existing is not None:
                    return
                db.add(
                    AICommentary(
                        match_id=match_id,
                        ball_id=ball_id,
                        ball_seq=ball_seq,
                        commentary=text,
                        provider=provider,
                        status="generated",
                        created_at=now,
                    )
                )
                db.add(
                    OutboxEvent(
                        aggregate_id=match_id,
                        event_type="commentary",
                        payload=payload,
                        created_at=now,
                    )
                )

        await asyncio.to_thread(_persist_commentary)
        self.outbox.trigger()

    async def _handle_innings_summary(self, match_id: str, cycle: int, innings_number: int) -> None:
        def _load_innings_card() -> dict[str, Any] | None:
            with session_scope() as db:
                existing = db.scalar(
                    select(InningsSummary).where(
                        InningsSummary.match_id == match_id,
                        InningsSummary.cycle == cycle,
                        InningsSummary.innings_number == innings_number,
                    )
                )
                if existing is not None:
                    return None
                card = compute_scorecard(db, match_id, cycle=cycle)
                return next(
                    (i for i in card["innings"] if i["innings_number"] == innings_number), None
                )

        inn_card = await asyncio.to_thread(_load_innings_card)
        if inn_card is None:
            return

        headline, highlights, provider = await generate_innings_summary(inn_card, self.gemini)
        batting_sorted = sorted(
            inn_card.get("batting", []), key=lambda x: (x["runs"], -x["balls"]), reverse=True
        )
        bowling_sorted = sorted(
            inn_card.get("bowling", []),
            key=lambda x: (x["wickets"], -x["runs_conceded"]),
            reverse=True,
        )
        top_bat = batting_sorted[0] if batting_sorted else None
        top_bowl = (
            bowling_sorted[0] if bowling_sorted and bowling_sorted[0]["wickets"] > 0 else None
        )
        poi_name = top_bat["name"] if top_bat else (top_bowl["name"] if top_bowl else None)
        hero_image_url = "/moments/innings.svg"

        now = datetime.now(UTC)
        payload = {
            "type": "innings_summary",
            "match_id": match_id,
            "cycle": cycle,
            "innings": innings_number,
            "batting_team": inn_card["batting_team"],
            "headline": headline,
            "highlights": highlights,
            "top_scorer_name": top_bat["name"] if top_bat else None,
            "top_scorer_runs": top_bat["runs"] if top_bat else None,
            "top_scorer_balls": top_bat["balls"] if top_bat else None,
            "top_bowler_name": top_bowl["name"] if top_bowl else None,
            "top_bowler_wickets": top_bowl["wickets"] if top_bowl else None,
            "top_bowler_runs": top_bowl["runs_conceded"] if top_bowl else None,
            "player_of_innings_name": poi_name,
            "hero_image_url": hero_image_url,
            "provider": provider,
            "timestamp": now.isoformat(),
        }
        def _persist_summary() -> None:
            with session_scope() as db:
                existing = db.scalar(
                    select(InningsSummary).where(
                        InningsSummary.match_id == match_id,
                        InningsSummary.cycle == cycle,
                        InningsSummary.innings_number == innings_number,
                    )
                )
                if existing is not None:
                    return
                db.add(
                    InningsSummary(
                        match_id=match_id,
                        cycle=cycle,
                        innings_number=innings_number,
                        batting_team=inn_card["batting_team"],
                        headline=headline,
                        highlights=highlights,
                        top_scorer_name=top_bat["name"] if top_bat else None,
                        top_scorer_runs=top_bat["runs"] if top_bat else None,
                        top_scorer_balls=top_bat["balls"] if top_bat else None,
                        top_bowler_name=top_bowl["name"] if top_bowl else None,
                        top_bowler_wickets=top_bowl["wickets"] if top_bowl else None,
                        top_bowler_runs=top_bowl["runs_conceded"] if top_bowl else None,
                        player_of_innings_name=poi_name,
                        hero_image_url=hero_image_url,
                        provider=provider,
                        created_at=now,
                    )
                )
                db.add(
                    OutboxEvent(
                        aggregate_id=match_id,
                        event_type="innings_summary",
                        payload=payload,
                        created_at=now,
                    )
                )

        await asyncio.to_thread(_persist_summary)
        self.outbox.trigger()

    async def _run(self) -> None:
        while True:
            try:
                job = await self._queue.get()
                await self.process_job(job)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("AI worker failed to process job; continuing")
