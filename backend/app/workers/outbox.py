"""Transactional outbox publisher — guarantees committed events are never silently lost."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.db.session import session_scope
from app.models import OutboxEvent
from app.realtime.infra import RealtimeInfra

logger = logging.getLogger(__name__)


class OutboxPublisher:
    def __init__(self, infra: RealtimeInfra, poll_interval: float = 0.25) -> None:
        self.infra = infra
        self.poll_interval = poll_interval
        self._task: asyncio.Task[None] | None = None
        self._wake = asyncio.Event()

    def trigger(self) -> None:
        self._wake.set()

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="outbox-publisher")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def flush_pending(self, batch_size: int = 100) -> int:
        published_count = 0
        with session_scope() as db:
            events = db.scalars(
                select(OutboxEvent)
                .where(OutboxEvent.published_at.is_(None))
                .order_by(OutboxEvent.created_at.asc())
                .limit(batch_size)
            ).all()

            for event in events:
                ok = await self.infra.publish(event.aggregate_id, event.payload)
                if ok:
                    event.published_at = datetime.now(UTC)
                    published_count += 1
                else:
                    event.retry_count += 1
        return published_count

    async def _run(self) -> None:
        while True:
            try:
                count = await self.flush_pending()
                if count > 0:
                    continue
                try:
                    await asyncio.wait_for(self._wake.wait(), timeout=self.poll_interval)
                    self._wake.clear()
                except TimeoutError:
                    pass
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Outbox publisher iteration failed")
                await asyncio.sleep(1.0)
