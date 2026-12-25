# Krikbuzz Live — Architecture

## 1. System Diagram

```mermaid
flowchart LR
  Client["Mobile-First React PWA<br/>(WS + REST + Offline Cache)"] -->|HTTP / WS| Nginx["Frontend Nginx / Caddy"]
  Nginx -->|/api & /ws| API["FastAPI Backend(s)<br/>(Auth, Scoring, WS Hub, Ask, Chat)"]
  API -->|SQLAlchemy TX| PG[("PostgreSQL<br/>Source of Truth + Outbox")]
  API -->|Pub/Sub, Streams, Leases, Rate Limit| Valkey[("Valkey / Redis")]
  Sim["Match Simulator<br/>(Leader-Leased, 3s/ball)"] -->|Atomic Ball + Outbox| PG
  Outbox["OutboxPublisher"] -->|Poll & Publish| Valkey
  API -->|Async Bounded Queue| AI["AIWorker<br/>(Commentary & Innings Summary)"]
  AI -->|Local /api/chat| Ollama["Ollama (gemma3:1b)"]
  AI -.->|Optional Cloud| Cloud["Groq / Gemini"]
```

## 2. Data Model

PostgreSQL is the durable source of truth (SQLite supported for local unit/contract tests):

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `users` | Accounts (`fan` / `admin`) | Argon2 password hashes; public signup forced to `fan` |
| `matches` | Match state & metadata | `current_cycle`, `last_seq` (monotonic across rollovers), `status` |
| `innings` | Per-cycle innings totals | `total_runs`, `wickets`, `legal_balls`, `target` |
| `balls` | Immutable delivery ledger | `UNIQUE(match_id, seq)`; drives scorecard, replay & analytics |
| `predictions` | Over bucket picks (`0-5`, `6-10`, `11+`) | `UNIQUE(user_id, match_id, cycle, innings, over_number)` |
| `advanced_predictions` | Match Call markets | Scoped by `cycle` (`UNIQUE` per user/match/cycle/innings/market) |
| `chat_messages` | Moderated fan chat | Persisted only after rate-limit & moderation pass |
| `ai_commentaries` | Per-ball AI/deterministic lines | `UNIQUE(ball_id)` |
| `innings_summaries` | End-of-innings 3 highlights | `UNIQUE(match_id, cycle, innings_number)` |
| `outbox_events` | Transactional outbox | Ensures at-least-once Pub/Sub delivery without dual-write races |

Old `demo` rollover cycles (`cycle < current_cycle - 1`) and published `outbox_events` older than 1 hour are pruned automatically on cycle rollover so database storage stays bounded.

## 3. Key Trade-Offs

- **Modular monolith + Transactional Outbox vs. microservices:** Keeping scoring, predictions settlement, and outbox inserts in a single PostgreSQL transaction eliminates dual-write inconsistency while still supporting multi-instance WebSocket fan-out via Valkey Pub/Sub (`--profile scale`).
- **Subscribe-and-buffer replay + Valkey Stream hot window:** Reconnecting clients (`WS /ws?matchId=<id>&since=<seq>`) are registered to buffer live events *before* reading missed balls (from Valkey Stream RAM first, PostgreSQL fallback), then deduplicated by `seq`—preventing gaps or duplicates during reconnects.
- **Async bounded AI + deterministic fallbacks vs. synchronous LLM calls:** Scoring and WebSocket fan-out never wait on LLM latency. `AIWorker` falls back to deterministic commentary when `qsize > 2` or on timeout, and `ask_match` enforces intent routing, read-only SQL allowlisting, and `is_numerically_grounded()` to prevent invented stats.
- **Single local 1B model (`gemma3:1b`) on 2 vCPU / 4 GB VM:** Capping Ollama at `1.0` vCPU / `2304m` RAM (`OLLAMA_MAX_LOADED_MODELS=1`) keeps FastAPI, PostgreSQL, and Valkey responsive under 50+ concurrent WebSocket clients while allowing fast local inference.

## 4. Deep-Dive Docs

- [Architecture & Walkthrough Answers (100k-fan scaling, replay, grounding)](docs/architecture.md)
- [Complete Architecture & Data Model Blueprint](docs/architecture_and_data_model.md)
- [Database Schema & Hot-Window Pattern](docs/database.md)
- [API & WebSocket Contract](docs/api.md)
