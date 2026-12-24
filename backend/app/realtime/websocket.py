"""WebSocket endpoint `/ws?matchId=<id>&since=<seq>` with zero-gap verified replay."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.db.session import session_scope
from app.models import Match
from app.services.match_engine import get_balls_since, get_recent_balls, serialize_match

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws")
async def match_websocket(
    websocket: WebSocket,
    matchId: str = Query(..., min_length=1, max_length=64),
    since: int | None = Query(default=None, ge=0),
) -> None:
    await websocket.accept()
    manager = websocket.app.state.ws_manager
    infra = websocket.app.state.infra

    # Step 1: Subscribe & start buffering live events BEFORE reading hot stream / DB.
    conn = await manager.register(websocket, matchId, replaying=True)
    last_replayed_seq = 0

    try:
        # Step 2: Confirm match exists and check expected head seq (prevents silent gaps!).
        def _get_head_seq() -> int | None:
            with session_scope() as db:
                match = db.get(Match, matchId)
                return None if match is None else match.last_seq

        expected_last_seq = await asyncio.to_thread(_get_head_seq)
        if expected_last_seq is None:
            await websocket.send_json({"type": "error", "detail": f"Match '{matchId}' not found"})
            await websocket.close(code=1008)
            return

        if since is not None:
            # Try Valkey/Redis hot-window stream only when head seq is verified current
            hot_balls = await infra.read_balls_since_hot(
                matchId, since, expected_last_seq=expected_last_seq
            )
            if hot_balls is not None:
                last_replayed_seq = since
                for ball_evt in hot_balls:
                    seq = int(ball_evt["seq"])
                    if seq > last_replayed_seq:
                        await websocket.send_json(ball_evt)
                        last_replayed_seq = seq
            else:
                # Durable PostgreSQL fallback (unbounded replay guarantees every missed ball!)
                def _load_missed() -> list[dict]:
                    with session_scope() as db:
                        return get_balls_since(db, matchId, since=since, limit=None)

                missed_balls = await asyncio.to_thread(_load_missed)
                last_replayed_seq = since
                for ball_evt in missed_balls:
                    seq = int(ball_evt["seq"])
                    if seq > last_replayed_seq:
                        await websocket.send_json(ball_evt)
                        last_replayed_seq = seq
        else:

            def _load_snapshot() -> tuple[dict, list[dict]]:
                with session_scope() as db:
                    match = db.get(Match, matchId)
                    assert match is not None
                    return serialize_match(db, match), get_recent_balls(db, matchId, limit=350)

            match_data, recent_balls = await asyncio.to_thread(_load_snapshot)
            last_replayed_seq = match_data["last_seq"]
            await websocket.send_json(
                {
                    "type": "snapshot",
                    "match_id": matchId,
                    "match": match_data,
                    "recent_balls": recent_balls,
                    "last_seq": last_replayed_seq,
                }
            )

        # Step 3: Drain buffered live events with seq deduplication and switch to live mode.
        await manager.finish_replay_and_go_live(conn, last_replayed_seq)
        manager.start_writer(conn)

        while not conn.closed:
            msg = await websocket.receive_text()
            if msg == "ping":
                await manager.enqueue_live(conn, {"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug(
            "WebSocket session ended", extra={"fields": {"match_id": matchId, "error": str(exc)}}
        )
    finally:
        await manager.unregister(conn)
