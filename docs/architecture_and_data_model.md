# Krikbuzz Live — Complete Architecture & Data Model Blueprint

> [!NOTE]
> Initial code was already scaffolded and tested in the workspace during the previous turn. **All further coding is paused** until you review and approve (or request edits to) this architecture, data model, and contract blueprint.

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Web Client (Mobile-First PWA)"]
        UI["React 18 + TypeScript + CSS Modules"]
        TQ["TanStack Query (REST Cache)"]
        WSClient["Native WebSocket Client (seq dedup + backoff)"]
        SW["Service Worker + Offline Snapshot"]
    end

    subgraph Edge["API & Real-Time Layer (FastAPI Modular Monolith)"]
        REST["REST API (/api/*)"]
        WS["WebSocket Hub (/ws?matchId&since)"]
        Auth["Auth & RBAC (Argon2 + PyJWT)"]
    end

    subgraph Domain["Domain Services"]
        Scoring["Pure Scoring Engine (Zero I/O)"]
        Engine["Transactional Match Engine"]
        Pred["Predictions & Leaderboard"]
        Chat["Chat (Rate Limit + Moderation)"]
        AI["AI Services (Commentary / Ask / Summary)"]
    end

    subgraph Workers["Async Background Workers"]
        Sim["Match Simulator (Leader Lease)"]
        Outbox["Outbox Publisher"]
        AIW["AI Commentary & Summary Worker"]
    end

    subgraph Data["Data & Messaging Infrastructure"]
        PG[("PostgreSQL (Source of Truth)")]
        VK[("Valkey / Redis (Pub/Sub, Lua RL, Lease)")]
        Gem["Google Gemini API (Optional, Fallback Ready)"]
    end

    UI --> TQ
    TQ --> REST
    UI --> WSClient
    WSClient --> WS
    UI -. "offline cache" .-> SW

    REST --> Auth
    REST --> Engine
    REST --> Pred
    REST --> Chat
    REST --> AI
    Engine --> Scoring

    Engine -- "1 atomic tx: ball + score + settle + outbox" --> PG
    Pred --> PG
    Chat --> PG
    AI -- "verified SQL stats" --> PG

    Sim --> Engine
    Outbox -- "poll/flush unpublished" --> PG
    Outbox -- "PUBLISH match:{id}:events" --> VK
    VK -- "PSUBSCRIBE match:*:events" --> WS
    Chat -- "Lua sliding window" --> VK
    Sim -- "NX EX lease" --> VK

    Sim -. "async queue" .-> AIW
    AIW --> Gem
    AIW --> PG
    AI --> Gem
```

### Architectural Principles
1. **Modular Monolith**: Clear internal boundaries (`api`, `core`, `db`, `models`, `schemas`, `services`, `realtime`, `workers`) without microservice deployment overhead.
2. **PostgreSQL as Source of Truth**: Every ball, score update, prediction, chat message, commentary, and outbox event is durably persisted. Valkey (open-source BSD drop-in for Redis) accelerates fan-out, rate limiting, and leader election — never the sole store.
3. **AI Never Blocks Core Flows**: Ball persistence and WebSocket broadcast finish in milliseconds. Commentary and innings summaries run asynchronously on a bounded queue with deterministic fallbacks.
4. **Pure Scoring Core**: `scoring.py` has zero DB/network dependencies so the demo simulator can later be replaced by a live third-party cricket feed.

---

## 2. Entity-Relationship Data Model

```mermaid
erDiagram
    USERS ||--o{ PREDICTIONS : submits
    USERS ||--o{ CHAT_MESSAGES : sends
    MATCHES ||--o{ INNINGS : contains
    MATCHES ||--o{ BALLS : records
    MATCHES ||--o{ PREDICTIONS : tracks
    MATCHES ||--o{ CHAT_MESSAGES : hosts
    MATCHES ||--o{ AI_COMMENTARIES : has
    MATCHES ||--o{ INNINGS_SUMMARIES : summarizes
    INNINGS ||--o{ BALLS : groups
    BALLS ||--o| AI_COMMENTARIES : described_by

    USERS {
        uuid id PK
        string name
        string email UK "indexed, lowercased"
        string password_hash "Argon2id"
        string role "CHECK IN ('fan','admin')"
        timestamptz created_at
        timestamptz updated_at
    }

    MATCHES {
        string id PK "e.g. demo"
        string name
        string team_a
        string team_b
        string status "upcoming | live | completed"
        int current_innings "1 or 2"
        int current_cycle "increments forever"
        int overs_per_innings "default 20"
        int last_seq "monotonic forever"
        timestamptz created_at
        timestamptz updated_at
    }

    INNINGS {
        uuid id PK
        string match_id FK
        int cycle
        int innings_number "1 or 2"
        string batting_team
        string bowling_team
        int total_runs "non-negative"
        int wickets "0 to 10"
        int legal_balls "non-negative"
        int target "nullable (innings 2)"
        string status "in_progress | completed"
        timestamptz created_at
        timestamptz updated_at
    }

    BALLS {
        uuid id PK
        string match_id FK
        uuid innings_id FK
        int seq "UNIQUE(match_id, seq)"
        int cycle
        int innings_number
        int over_number "1-indexed"
        int ball_number "1-indexed"
        int batter_runs "non-negative"
        int extras "non-negative"
        int total_runs "non-negative"
        string extra_type "wide | no_ball | bye | leg_bye"
        boolean is_legal "false for wide or no_ball"
        boolean wicket
        string wicket_type "nullable"
        string dismissed_batter "nullable"
        string striker
        string non_striker
        string bowler
        int score_runs "snapshot after ball"
        int score_wickets "snapshot after ball"
        int score_legal_balls "snapshot after ball"
        int score_target "nullable"
        timestamptz created_at
    }

    PREDICTIONS {
        uuid id PK
        uuid user_id FK
        string match_id FK
        int cycle
        int innings
        int over_number "1-indexed"
        string bucket "0-5 | 6-10 | 11+"
        int actual_runs "nullable"
        string actual_bucket "nullable"
        int points "0 | 3 | 10 | NULL"
        string status "pending | scored"
        timestamptz created_at
        timestamptz updated_at
    }

    CHAT_MESSAGES {
        uuid id PK
        uuid user_id FK
        string user_name "denormalized"
        string match_id FK
        text text
        string moderation_status "approved | fallback_approved | blocked"
        timestamptz created_at
    }

    AI_COMMENTARIES {
        uuid id PK
        string match_id FK
        uuid ball_id FK "UNIQUE"
        int ball_seq
        text commentary
        string provider "gemini | groq | deterministic"
        string status
        timestamptz created_at
    }

    INNINGS_SUMMARIES {
        uuid id PK
        string match_id FK
        int cycle
        int innings_number
        string batting_team
        string headline
        jsonb highlights "array of 3 strings"
        string provider
        timestamptz created_at
    }

    OUTBOX_EVENTS {
        uuid id PK
        string aggregate_id "match_id"
        string event_type "ball | commentary | chat | leaderboard_update"
        jsonb payload
        timestamptz created_at
        timestamptz published_at "nullable"
        int retry_count
    }
```

### Critical Constraints & Indexes

| Table | Constraint / Index | Purpose |
|---|---|---|
| `users` | `UNIQUE(email)`, `ix_users_email` | Fast login lookup, prevent duplicate accounts |
| `innings` | `UNIQUE(match_id, cycle, innings_number)` | Exactly one innings 1 & 2 per match cycle |
| `balls` | `UNIQUE(match_id, seq)`, `ix_balls_match_seq` | Strict ordering & fast replay (`WHERE seq > :since`) |
| `balls` | `ix_balls_match_cycle_innings_over` | Fast over-total aggregation & lock check |
| `predictions` | `UNIQUE(user_id, match_id, cycle, innings, over_number)` | Guarantees **no double predictions** even under race conditions |
| `predictions` | `ix_predictions_settlement` | Instant lookup of pending rows at over completion |
| `predictions` | `ix_predictions_leaderboard` | Fast ranked points/accuracy aggregation |
| `chat_messages` | `ix_chat_match_created` | Paginated chat history by match & time |
| `outbox_events` | `ix_outbox_unpublished (published_at, created_at)` | Sub-millisecond unpublished polling |
| `innings_summaries` | `UNIQUE(match_id, cycle, innings_number)` | Exactly one G2 summary per completed innings |

> [!IMPORTANT]
> **Monotonic Sequence Across Loops:** When `demo` completes Innings 2, `current_cycle` increments (`1 → 2`) and `current_innings` resets to `1`, while `last_seq` **never resets**. This guarantees reconnecting clients passing `?since=<lastSeq>` never miss events or receive colliding sequence numbers.

---

## 3. Core Flows & State Machines

### 3.1 Zero-Gap WebSocket Reconnection & Replay

```mermaid
sequenceDiagram
    participant C as Web Client
    participant WS as WS Handler
    participant M as ConnectionManager
    participant DB as PostgreSQL
    participant VK as Valkey / Redis

    Note over C: Network drops at seq = 100
    C->>WS: Connect /ws?matchId=demo&since=100
    WS->>M: register(replaying=true) — start buffering live events
    par Concurrent ball #103 committed during replay
        VK-->>M: ball seq=103 arrives
        M-->>M: appended to conn.buffer (NOT dropped)
    and Replay query
        WS->>DB: SELECT * FROM balls WHERE match_id='demo' AND seq > 100 ORDER BY seq ASC
        DB-->>WS: balls [101, 102]
    end
    WS-->>C: send ball 101
    WS-->>C: send ball 102
    WS->>M: finish_replay_and_go_live(last_replayed=102)
    M-->>M: sort buffer, drop seq <= 102, set replaying=false
    M-->>C: flush buffered ball 103
    Note over C,VK: Normal live delivery continues; client also ignores seq <= lastSeenSeq
```

### 3.2 Ball Commit & Transactional Outbox Flow

```mermaid
sequenceDiagram
    participant Sim as Match Simulator
    participant Eng as Match Engine
    participant DB as PostgreSQL
    participant OB as Outbox Publisher
    participant VK as Valkey / Redis
    participant AIW as AI Worker

    Sim->>Eng: commit_delivery(match_id, delivery)
    Eng->>DB: BEGIN + SELECT match FOR UPDATE
    Eng->>Eng: scoring.apply_delivery() (pure rules)
    Eng->>DB: UPDATE match.last_seq, UPDATE innings
    Eng->>DB: INSERT ball + settle predictions (if over ended) + INSERT outbox_event
    Eng->>DB: COMMIT
    Eng-->>Sim: CommitBallResult (ball_id, ball_event)
    Sim->>OB: flush_pending()
    OB->>VK: PUBLISH match:demo:events
    OB->>DB: UPDATE outbox_events SET published_at = NOW()
    Sim--)AIW: enqueue_commentary(ball_id) (non-blocking)
    AIW--)OB: persist ai_commentaries + outbox 'commentary' event
```

### 3.3 Prediction Lifecycle & Scoring State Machine

```mermaid
stateDiagram-v2
    [*] --> Open: Over N has 0 deliveries
    Open --> Locked: First delivery of Over N committed
    Open --> Pending: Fan submits bucket ('0-5', '6-10', or '11+')
    Pending --> Scored: 6th legal ball or innings end
    Locked --> Rejected409: Late submission attempted
    Pending --> Rejected409: Duplicate/modify attempted

    state Scored {
        [*] --> Exact10: exact bucket match (diff 0)
        [*] --> Adjacent3: adjacent bucket match (diff 1)
        [*] --> Miss0: opposite bucket (diff 2)
    }
```

### 3.4 Grounded "Ask the Match" Guardrail Pipeline

```mermaid
flowchart LR
    Q["User Question"] --> IC["Intent Classifier (12 supported intents)"]
    IC -->|unsupported| R1["Honest Refusal (grounded: false)"]
    IC -->|supported| SQL["Verified SQL Query (recomputed from balls)"]
    SQL -->|no data yet| R2["Honest Refusal (e.g. target in Innings 1)"]
    SQL -->|facts JSON| GEM["Gemini Narration (1-2 sentences, temp 0.1)"]
    GEM --> VER["Numeric Fidelity Check (all numbers in facts?)"]
    VER -->|pass| OK["Return Gemini Answer + data_snapshot"]
    VER -->|hallucinated / timeout / no key| FB["Return Deterministic Verified Answer"]
```

### 3.5 Chat Moderation & Rate Limit Pipeline

```mermaid
flowchart LR
    Msg["POST /chat {text}"] --> RL["Valkey Lua Sliding Window (5 msgs / 10s)"]
    RL -->|exceeded| E429["HTTP 429 + Retry-After"]
    RL -->|allowed| DMod["Stage 1: Deterministic Filter (profanity/hate/spam)"]
    DMod -->|blocked| E422["HTTP 422 (NOT persisted or broadcast)"]
    DMod -->|pass| GMod["Stage 2: Gemini Safety Verdict (2.5s timeout)"]
    GMod -->|blocked| E422
    GMod -->|approved / timeout fallback| Save["Tx: INSERT chat_messages + outbox_events"]
    Save --> Pub["Broadcast via Valkey Pub/Sub to WS clients"]
```

---

## 4. API & Auth Boundary Matrix

| Endpoint | Auth | Rate Limit | Failure Codes |
|---|---|---|---|
| `GET /api/health` | Public | — | Returns **exact** `{"status":"ok"}` |
| `GET /api/health/ready` | Public | — | DB, Pub/Sub, AI provider, WS client count |
| `POST /api/auth/signup` | Public | — | `409` duplicate email; **always forces `role="fan"`** |
| `POST /api/auth/login` | Public | — | `401` invalid credentials |
| `GET /api/auth/me` | Bearer | — | `401` invalid/expired token |
| `GET /api/matches` / `/:id` | Public | — | `404` unknown match |
| `GET /api/matches/:id/balls?since=` | Public | — | `404` unknown match |
| `GET /api/matches/:id/scorecard` | Public | — | Recomputed from `balls` (single source of truth) |
| `GET /api/matches/:id/leaderboard` | Public | — | Tie-break: `total_points DESC, exact DESC, total ASC` |
| `POST /api/matches/:id/predictions` | Bearer | — | `401`, `409` locked/duplicate, `422` bad bucket |
| `GET /api/matches/:id/predictions/me` | Bearer | — | `401`, `404` |
| `GET /api/matches/:id/chat` | Public | — | `404` |
| `POST /api/matches/:id/chat` | Bearer | 5 / 10s | `401`, `422` abusive, `429` + `Retry-After` |
| `POST /api/matches/:id/ask` | Bearer | 15 / 30s | `401`, `429` |
| `POST /api/matches/:id/simulate` | **Admin** | — | `401` unauth, **`403` fan** |
| `WS /ws?matchId=<id>&since=<seq>` | Public | — | Code `1008` unknown match |

---

## 5. Open Design Review Points (Confirm Before Any Further Code Changes)

Please review and let me know if you want any of these changed:

1. **Public vs. Authenticated `POST /api/matches/:id/chat` moderation counting:** Currently the rate-limit check runs *before* moderation (so spam bursts can't burn Gemini moderation tokens). Confirm if you prefer keeping that order.
2. **Scorecard storage:** `innings` caches `total_runs`, `wickets`, `legal_balls` transactionally for O(1) scoreboard reads, while `compute_scorecard()` derives batting/bowling/extras/FoW strictly from `balls`. Confirm this hybrid approach works for you.
3. **Database tables & fields:** Any additional columns you want (e.g., player IDs instead of names, match `toss_winner`, user `avatar_url`, or soft deletes on chat messages)?
4. **Redis/Valkey Stream vs. Postgres replay:** Right now replay reads directly from PostgreSQL (`ix_balls_match_seq`), which is ideal for durability and hackathon scale. Do you want to keep that or also add a Valkey Stream hot-window cache?
5. **Next step once approved:** We can apply any requested schema/architecture tweaks, commit clean milestone commits to Git, and (optionally) run against live PostgreSQL + Valkey + Playwright E2E tests.
