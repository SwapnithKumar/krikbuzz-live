"""WebSocket ConnectionManager with zero-gap replay + sequence deduplication."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass(eq=False)
class ClientConnection:
    websocket: WebSocket
    match_id: str
    queue: asyncio.Queue[dict[str, Any]] = field(default_factory=lambda: asyncio.Queue(maxsize=500))
    last_sent_seq: int = 0
    replaying: bool = False
    buffer: list[dict[str, Any]] = field(default_factory=list)
    closed: bool = False
    writer_task: asyncio.Task[None] | None = None


class ConnectionManager:
    """Manages per-match WebSocket clients with bounded queues and concurrent non-blocking fan-out."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[ClientConnection]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def register(
        self, websocket: WebSocket, match_id: str, *, replaying: bool = True
    ) -> ClientConnection:
        conn = ClientConnection(websocket=websocket, match_id=match_id, replaying=replaying)
        async with self._lock:
            self._rooms[match_id].add(conn)
        return conn

    async def unregister(self, conn: ClientConnection) -> None:
        conn.closed = True
        if conn.writer_task is not None:
            conn.writer_task.cancel()
            try:
                await conn.writer_task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
            conn.writer_task = None
        async with self._lock:
            room = self._rooms.get(conn.match_id)
            if room is not None:
                room.discard(conn)
                if not room:
                    self._rooms.pop(conn.match_id, None)

    def start_writer(self, conn: ClientConnection) -> None:
        conn.writer_task = asyncio.create_task(
            self._writer_loop(conn), name=f"ws-writer-{conn.match_id}"
        )

    async def _writer_loop(self, conn: ClientConnection) -> None:
        try:
            while not conn.closed:
                payload = await conn.queue.get()
                if payload.get("type") == "ball":
                    seq = int(payload.get("seq", 0))
                    if seq <= conn.last_sent_seq:
                        continue
                    conn.last_sent_seq = seq
                await conn.websocket.send_json(payload)
        except asyncio.CancelledError:
            raise
        except Exception:
            conn.closed = True
            try:
                await conn.websocket.close(code=1011)
            except Exception:
                pass

    async def _close_slow_client(self, conn: ClientConnection) -> None:
        try:
            await conn.websocket.close(code=1013)
        except Exception:
            pass

    async def enqueue_live(self, conn: ClientConnection, payload: dict[str, Any]) -> None:
        if conn.closed:
            return
        try:
            conn.queue.put_nowait(payload)
        except asyncio.QueueFull:
            logger.warning(
                "Closing slow WebSocket client due to full outbound queue",
                extra={"fields": {"match_id": conn.match_id}},
            )
            conn.closed = True
            asyncio.create_task(self._close_slow_client(conn))

    async def finish_replay_and_go_live(
        self, conn: ClientConnection, last_replayed_seq: int
    ) -> None:
        """Drain events buffered during DB replay, deduplicating balls by seq, then go live."""
        overflow = False
        async with self._lock:
            conn.last_sent_seq = max(conn.last_sent_seq, last_replayed_seq)
            buffered = list(conn.buffer)
            conn.buffer.clear()
            for evt in buffered:
                if evt.get("type") == "ball":
                    seq = int(evt.get("seq", 0))
                    if seq <= conn.last_sent_seq:
                        continue
                try:
                    conn.queue.put_nowait(evt)
                except asyncio.QueueFull:
                    overflow = True
                    conn.closed = True
                    break
            conn.replaying = False
        if overflow:
            logger.warning(
                "Closing slow WebSocket client due to full outbound queue during replay drain",
                extra={"fields": {"match_id": conn.match_id}},
            )
            asyncio.create_task(self._close_slow_client(conn))

    async def broadcast(self, match_id: str, payload: dict[str, Any]) -> None:
        async with self._lock:
            clients = list(self._rooms.get(match_id, ()))
            if not clients:
                return
            to_enqueue: list[ClientConnection] = []
            for conn in clients:
                if conn.closed:
                    continue
                if conn.replaying:
                    if len(conn.buffer) < 1000:
                        conn.buffer.append(payload)
                else:
                    to_enqueue.append(conn)
        for conn in to_enqueue:
            await self.enqueue_live(conn, payload)

    async def client_count(self, match_id: str | None = None) -> int:
        async with self._lock:
            if match_id is not None:
                return len(self._rooms.get(match_id, ()))
            return sum(len(room) for room in self._rooms.values())
