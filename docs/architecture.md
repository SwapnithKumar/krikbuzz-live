# Krikbuzz Live — Architecture & Walkthrough

## 1. System Overview

Krikbuzz Live is a **modular monolith** built with FastAPI, SQLAlchemy 2.0, PostgreSQL, Valkey/Redis (wire-compatible), Google Gemini, and React + TypeScript + CSS Modules.

PostgreSQL is the durable **source of truth**; Valkey/Redis handles Pub/Sub fan-out across instances, atomic Lua sliding-window rate limiting, and simulator leader-lease coordination.

## 2. Transactional Outbox & Multi-Instance Scaling (G1)

Every committed ball executes in **one atomic database transaction**:
1. Row-lock the match record (`SELECT ... FOR UPDATE` on PostgreSQL).
2. Increment `last_seq` monotonically (**never reset across demo match cycles**).
3. Insert the `balls` row and update `innings` totals.
4. Settle all pending `predictions` atomically if the over or innings completed.
5. Insert corresponding `outbox_events` rows (`ball`, `leaderboard_update`, `match_status`).
6. Commit.

An async `OutboxPublisher` publishes uncommitted events to `match:{id}:events` on Valkey/Redis Pub/Sub and marks `published_at`. Every FastAPI instance subscribes via `PSUBSCRIBE match:*:events` and fans out to its local WebSocket clients.

---

## 3. Walkthrough Question 1: How does a reconnecting fan get missed balls without gaps or duplicates?

The client tracks its highest processed integer sequence number (`lastSeqRef`) and reconnects with exponential backoff to:

```text
WS /ws?matchId=demo&since=<lastSeq>
```

On the server (`backend/app/realtime/websocket.py` + `manager.py`):
1. **Subscribe & buffer first**: Before querying PostgreSQL, the connection is registered in `replaying=True` mode so any ball committed during the DB query is appended to its per-connection memory buffer.
2. **Replay from durable store**: Query `SELECT ... FROM balls WHERE match_id = :id AND seq > :since ORDER BY seq ASC` and stream each missed ball in strict ascending order, tracking `last_replayed_seq`.
3. **Atomic drain & deduplicate**: Under the manager lock, flip `replaying=False`, sort buffered ball events by `seq`, drop any event with `seq <= last_replayed_seq`, enqueue the remainder, and switch to live streaming.
4. **Client-side defense in depth**: The React hook (`useMatchStream.ts`) ignores any incoming ball with `ball.seq <= lastSeqRef.current`.

If a Redis/Valkey blip occurs mid-match, committed balls remain safely in PostgreSQL and are replayed cleanly on reconnect.

---

## 4. Walkthrough Question 2: How do we stop the AI from inventing stats?

Three independent guardrails enforce zero hallucination in `backend/app/services/ai/ask_match.py`:

1. **No free-form SQL or open-ended generation**: Every question is mapped to a fixed catalogue of 12 supported intents (`highest_scorer`, `most_wickets`, `current_score`, `run_rate`, `target`, `runs_required`, `wickets_fallen`, `previous_over`, `recent_balls`, `extras_breakdown`, `boundaries`, `match_summary`). Anything outside the catalogue (future predictions, career stats, weather, toss) maps to `unsupported` and immediately returns an honest refusal.
2. **Verified DB Facts Packet**: Python executes deterministic SQLAlchemy queries against PostgreSQL (recomputing batting/bowling totals directly from `balls`) and checks answerability (e.g., refusing `target` in Innings 1 or `most_wickets` when 0 wickets have fallen). Gemini only receives that small JSON facts packet and is instructed to narrate in 1–2 sentences without altering any number.
3. **Post-generation numeric fidelity verifier**: `is_numerically_grounded()` extracts every numeric token from Gemini's output and confirms it exists in the verified JSON facts packet (handling float normalization like `150` vs `150.0`). If Gemini invents a number, times out, or is unconfigured, the API automatically returns the deterministic verified template response.

Per-ball commentary (`commentary.py`) runs on a separate bounded async queue so Gemini latency or outages **never** block score commits or WebSocket fan-out.

---

## 5. Walkthrough Question 3: What breaks first at 100,000 concurrent fans?

In rough order of failure and how to evolve past each bottleneck:

1. **Single WebSocket gateway process (memory, FD limits, Python event-loop fan-out):**
   - At 100k open sockets, a single process hits OS file-descriptor limits (`ulimit -n`), ~1–3 GB+ of socket/queue memory, and serial `send_json` loop latency exceeds the 1s SLO.
   - *Fix:* Stateless horizontal WS gateway pool (e.g. 10–20 Go/Rust/Node/uvloop nodes behind an L4/L7 load balancer), pre-serializing JSON **once** per ball instead of per client, and using hierarchical pub/sub or fan-out relays.
2. **Reconnect thundering herd hitting PostgreSQL:**
   - When a cell tower drops 10,000 fans simultaneously, all 10k reconnect with `?since=N` and trigger `SELECT * FROM balls WHERE seq > N` on the primary DB.
   - *Fix:* Serve recent replay windows from a **Valkey/Redis Stream or ring buffer** (e.g. last 300 balls in RAM), route deep history to read replicas, and add client jitter on reconnect backoff.
3. **Single Valkey/Redis Pub/Sub channel throughput:**
   - Fanning out every ball and chat message to dozens of gateways over one Pub/Sub node saturates egress bandwidth and single-thread CPU.
   - *Fix:* Partition by match/region using Redis Cluster / NATS JetStream / Kafka, and throttle or sample high-volume fan chat bursts (`batch every 250ms`).
4. **Synchronous database writes & AI API quota limits:**
   - Chat writes and prediction submissions during the final over spike write IOPS; Gemini API rate limits saturate if called per message.
   - *Fix:* Batch/async chat persistence, queue prediction settlement in background workers, and rely on fast deterministic moderation/commentary fallback under burst load.
