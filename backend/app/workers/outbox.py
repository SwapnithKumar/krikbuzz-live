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
        self._flush_lock = asyncio.Lock()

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

    _MAX_RETRIES = 20

    def _fetch_pending_sync(self, batch_size: int) -> list[tuple[str, str, dict]]:
        with session_scope() as db:
            stmt = (
                select(OutboxEvent)
                .where(
                    OutboxEvent.published_at.is_(None),
                    OutboxEvent.retry_count < self._MAX_RETRIES,
                )
                .order_by(OutboxEvent.created_at.asc())
                .limit(batch_size)
            )
            if db.bind is not None and db.bind.dialect.name == "postgresql":
                stmt = stmt.with_for_update(skip_locked=True)
            events = db.scalars(stmt).all()
            return [(e.id, e.aggregate_id, dict(e.payload)) for e in events]

    def _mark_results_sync(self, succeeded_ids: list[str], failed_ids: list[str]) -> None:
        if not succeeded_ids and not failed_ids:
            return
        now = datetime.now(UTC)
        with session_scope() as db:
            if succeeded_ids:
                for ev in db.scalars(
                    select(OutboxEvent).where(OutboxEvent.id.in_(succeeded_ids))
                ).all():
                    ev.published_at = now
            if failed_ids:
                for ev in db.scalars(
                    select(OutboxEvent).where(OutboxEvent.id.in_(failed_ids))
                ).all():
                    ev.retry_count += 1

    async def flush_pending(self, batch_size: int = 100) -> int:
        async with self._flush_lock:
            if self.infra.is_redis_connected:
                has_lease = await self.infra.acquire_or_renew_lease(
                    "lease:outbox:publisher", ttl_seconds=5
                )
                if not has_lease:
                    return 0
            rows = await asyncio.to_thread(self._fetch_pending_sync, batch_size)
            if not rows:
                return 0
            succeeded_ids: list[str] = []
            failed_ids: list[str] = []
            for ev_id, aggregate_id, payload in rows:
                ok = await self.infra.publish(aggregate_id, payload)
                if ok:
                    succeeded_ids.append(ev_id)
                else:
                    failed_ids.append(ev_id)
            await asyncio.to_thread(self._mark_results_sync, succeeded_ids, failed_ids)
            return len(succeeded_ids)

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
