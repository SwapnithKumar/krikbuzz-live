"""Distributed EventBus, RateLimiter, and LeaderLease backed by Valkey/Redis with graceful fallback."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from typing import Any

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)

EventCallback = Callable[[str, dict[str, Any]], Awaitable[None]]

# Atomic sliding-window rate limit script (works identically on Valkey and Redis)
_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local max_count = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now_ms - window_ms)
local count = redis.call('ZCARD', key)
if count >= max_count then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_ms = window_ms
    if #oldest >= 2 then
        retry_ms = math.max(1, math.floor(tonumber(oldest[2]) + window_ms - now_ms))
    end
    return {0, retry_ms}
end
redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, window_ms + 1000)
return {1, 0}
"""

_RELEASE_LOCK_LUA = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""

_ACQUIRE_OR_RENEW_LOCK_LUA = """
local holder = redis.call('GET', KEYS[1])
if not holder then
    redis.call('SET', KEYS[1], ARGV[1], 'EX', tonumber(ARGV[2]))
    return 1
elseif holder == ARGV[1] then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]))
    return 1
end
return 0
"""


class RealtimeInfra:
    """Manages Valkey/Redis Pub/Sub, Stream hot-window replay, snapshot cache, rate limits, and leases."""

    HOT_STREAM_MAXLEN = 300

    def __init__(self, redis_url: str) -> None:
        self.redis_url = redis_url
        self._redis: aioredis.Redis | None = None
        self._pubsub_redis: aioredis.Redis | None = None
        self._pubsub_task: asyncio.Task[None] | None = None
        self._using_redis = False
        self._callbacks: list[EventCallback] = []
        self._local_windows: dict[str, deque[float]] = defaultdict(deque)
        self._local_ball_streams: dict[str, deque[dict[str, Any]]] = defaultdict(
            lambda: deque(maxlen=self.HOT_STREAM_MAXLEN)
        )
        self._local_snapshots: dict[str, dict[str, Any]] = {}
        self._local_lock = asyncio.Lock()
        self._instance_id = str(uuid.uuid4())
        self._started = False

    @property
    def is_redis_connected(self) -> bool:
        return self._using_redis

    def subscribe_local(self, callback: EventCallback) -> None:
        self._callbacks.append(callback)

    async def start(self) -> None:
        if self._started:
            return
        self._started = True
        if self.redis_url:
            client: aioredis.Redis | None = None
            pubsub_client: aioredis.Redis | None = None
            try:
                client = aioredis.from_url(
                    self.redis_url,
                    decode_responses=True,
                    socket_connect_timeout=1.5,
                    socket_timeout=2.0,
                )
                await client.ping()
                # Dedicated client for Pub/Sub with socket_timeout=None so idle
                # periods longer than 2s don't trigger TimeoutError and drop messages.
                pubsub_client = aioredis.from_url(
                    self.redis_url,
                    decode_responses=True,
                    socket_connect_timeout=1.5,
                    socket_timeout=None,
                    health_check_interval=30,
                )
                self._redis = client
                self._pubsub_redis = pubsub_client
                self._using_redis = True
                self._pubsub_task = asyncio.create_task(
                    self._listen_pubsub(), name="redis-pubsub-listener"
                )
                logger.info(
                    "Connected to Valkey/Redis for Pub/Sub, rate limiting, and leases",
                    extra={"fields": {"redis_url": self.redis_url.split("@")[-1]}},
                )
                return
            except Exception as exc:
                for partial in (pubsub_client, client):
                    if partial is not None:
                        try:
                            await partial.aclose()
                        except Exception:
                            pass
                logger.warning(
                    "Valkey/Redis unreachable; running with single-instance in-memory event bus fallback",
                    extra={"fields": {"error": str(exc)}},
                )
                self._redis = None
                self._pubsub_redis = None
                self._using_redis = False

    async def stop(self) -> None:
        if self._pubsub_task:
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
            self._pubsub_task = None
        if self._pubsub_redis is not None:
            try:
                await self._pubsub_redis.aclose()
            except Exception:
                pass
            self._pubsub_redis = None
        if self._redis is not None:
            try:
                await self._redis.aclose()
            except Exception:
                pass
            self._redis = None
        self._using_redis = False
        self._started = False

    async def _listen_pubsub(self) -> None:
        pubsub_client = self._pubsub_redis or self._redis
        assert pubsub_client is not None
        while True:
            pubsub = pubsub_client.pubsub()
            try:
                await pubsub.psubscribe("match:*:events")
                async for message in pubsub.listen():
                    if message.get("type") != "pmessage":
                        continue
                    channel = str(message.get("channel", ""))
                    raw = message.get("data")
                    if not isinstance(raw, str):
                        continue
                    parts = channel.split(":")
                    if len(parts) < 3:
                        continue
                    match_id = parts[1]
                    try:
                        payload = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    await self._fanout_local(match_id, payload)
            except asyncio.CancelledError:
                try:
                    await pubsub.punsubscribe("match:*:events")
                    await pubsub.aclose()
                except Exception:
                    pass
                raise
            except Exception as exc:
                logger.warning(
                    "Pub/Sub listener error; retrying in 1s", extra={"fields": {"error": str(exc)}}
                )
                try:
                    await pubsub.aclose()
                except Exception:
                    pass
                await asyncio.sleep(1.0)

    async def _fanout_local(self, match_id: str, payload: dict[str, Any]) -> None:
        for cb in list(self._callbacks):
            try:
                await cb(match_id, payload)
            except Exception:
                logger.exception("Error in local event bus callback")

    async def publish(self, match_id: str, payload: dict[str, Any]) -> bool:
        """Publish an event to Valkey/Redis Pub/Sub and keep hot-window ball stream warm."""
        if payload.get("type") == "ball":
            await self.append_ball_stream(match_id, payload)
        if self._using_redis and self._redis is not None:
            try:
                await self._redis.publish(
                    f"match:{match_id}:events", json.dumps(payload, default=str)
                )
                return True
            except Exception as exc:
                logger.warning(
                    "Redis publish failed; delivering locally while outbox retains durability",
                    extra={"fields": {"error": str(exc), "match_id": match_id}},
                )
                await self._fanout_local(match_id, payload)
                return False
        await self._fanout_local(match_id, payload)
        return True

    async def append_ball_stream(self, match_id: str, ball_event: dict[str, Any]) -> None:
        """Write-once, read-from-RAM hot window (Valkey/Redis Stream XADD MAXLEN ~ 300)."""
        seq = int(ball_event.get("seq", 0))
        if seq <= 0:
            return
        if self._using_redis and self._redis is not None:
            try:
                await self._redis.xadd(
                    f"match:{match_id}:balls",
                    {"seq": str(seq), "data": json.dumps(ball_event, default=str)},
                    maxlen=self.HOT_STREAM_MAXLEN,
                    approximate=True,
                )
            except Exception as exc:
                logger.warning(
                    "Redis XADD failed; falling back to local ring buffer",
                    extra={"fields": {"error": str(exc), "match_id": match_id}},
                )
        ring = self._local_ball_streams[match_id]
        if not ring or int(ring[-1].get("seq", 0)) < seq:
            ring.append(ball_event)

    async def read_balls_since_hot(
        self, match_id: str, since: int, expected_last_seq: int | None = None
    ) -> list[dict[str, Any]] | None:
        """Return balls with seq > since from RAM/Valkey Stream if gap-free & current, else None."""
        if self._using_redis and self._redis is not None:
            try:
                entries = await self._redis.xrange(f"match:{match_id}:balls", "-", "+")
                if entries:
                    parsed: list[dict[str, Any]] = []
                    for _entry_id, fields in entries:
                        raw = fields.get("data")
                        if raw:
                            parsed.append(json.loads(raw))
                    if parsed:
                        oldest_seq = int(parsed[0].get("seq", 0))
                        newest_seq = int(parsed[-1].get("seq", 0))
                        if oldest_seq <= since + 1 and (
                            expected_last_seq is None or newest_seq >= expected_last_seq
                        ):
                            filtered = [b for b in parsed if int(b.get("seq", 0)) > since]
                            seqs = [int(b.get("seq", 0)) for b in filtered]
                            if seqs == list(range(since + 1, newest_seq + 1)):
                                return filtered
                        return None
            except Exception as exc:
                logger.warning(
                    "Redis XRANGE failed; falling back to local/DB replay",
                    extra={"fields": {"error": str(exc), "match_id": match_id}},
                )

        ring = self._local_ball_streams.get(match_id)
        if not ring:
            return None
        oldest_seq = int(ring[0].get("seq", 0))
        newest_seq = int(ring[-1].get("seq", 0))
        if oldest_seq <= since + 1 and (
            expected_last_seq is None or newest_seq >= expected_last_seq
        ):
            filtered = [b for b in ring if int(b.get("seq", 0)) > since]
            seqs = [int(b.get("seq", 0)) for b in filtered]
            if seqs == list(range(since + 1, newest_seq + 1)):
                return filtered
        return None

    async def cache_match_snapshot(
        self, match_id: str, snapshot: dict[str, Any], ttl_seconds: int = 30
    ) -> None:
        """Cache latest match scoreboard snapshot in Valkey/Redis RAM for burst reads."""
        self._local_snapshots[match_id] = snapshot
        if self._using_redis and self._redis is not None:
            try:
                await self._redis.set(
                    f"match:{match_id}:snapshot",
                    json.dumps(snapshot, default=str),
                    ex=ttl_seconds,
                )
            except Exception:
                pass

    async def get_cached_match_snapshot(self, match_id: str) -> dict[str, Any] | None:
        if self._using_redis and self._redis is not None:
            try:
                raw = await self._redis.get(f"match:{match_id}:snapshot")
                if raw:
                    return json.loads(raw)
            except Exception:
                pass
        return self._local_snapshots.get(match_id)

    async def check_rate_limit(
        self, key: str, max_count: int, window_seconds: int
    ) -> tuple[bool, int]:
        """Sliding-window rate limiter. Returns (allowed, retry_after_seconds)."""
        window_ms = window_seconds * 1000
        now_ms = int(time.time() * 1000)

        if self._using_redis and self._redis is not None:
            try:
                member = f"{now_ms}-{uuid.uuid4().hex[:8]}"
                result = await self._redis.eval(
                    _SLIDING_WINDOW_LUA, 1, key, now_ms, window_ms, max_count, member
                )
                allowed = int(result[0]) == 1
                retry_ms = int(result[1])
                retry_sec = max(1, (retry_ms + 999) // 1000) if not allowed else 0
                return allowed, retry_sec
            except Exception as exc:
                logger.warning(
                    "Redis rate limiter error; falling back to local window",
                    extra={"fields": {"error": str(exc)}},
                )

        async with self._local_lock:
            now = time.monotonic()
            bucket = self._local_windows[key]
            cutoff = now - window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_count:
                retry_sec = max(1, int((bucket[0] + window_seconds - now) + 0.999))
                return False, retry_sec
            bucket.append(now)
            # Periodically prune stale empty rate-limit keys in fallback mode
            if len(self._local_windows) > 1000:
                stale = [k for k, v in self._local_windows.items() if not v or v[-1] <= cutoff]
                for k in stale:
                    self._local_windows.pop(k, None)
            return True, 0

    async def try_acquire_lease(self, lock_key: str, ttl_seconds: int = 10) -> bool:
        """Distributed leader lease for simulator coordination."""
        if self._using_redis and self._redis is not None:
            try:
                res = await self._redis.eval(
                    _ACQUIRE_OR_RENEW_LOCK_LUA, 1, lock_key, self._instance_id, ttl_seconds
                )
                return int(res) == 1
            except Exception as exc:
                logger.warning(
                    "Redis lease acquisition failed",
                    extra={"fields": {"error": str(exc), "lock_key": lock_key}},
                )
                return False
        return True

    async def release_lease(self, lock_key: str) -> None:
        if self._using_redis and self._redis is not None:
            try:
                await self._redis.eval(_RELEASE_LOCK_LUA, 1, lock_key, self._instance_id)
            except Exception:
                pass
