# Krikbuzz Live

**Your Real-Time Cricket Match Centre, Powered by AI.**

A full-stack, mobile-first real-time cricket match centre featuring sub-second WebSocket fan-out, zero-gap sequence replay, accurate cricket scoring, continuous demo match simulation, over predictions & live leaderboard, moderated rate-limited fan chat, asynchronous per-ball AI commentary, AI innings summaries, and a zero-hallucination **Ask the Match** assistant.

## Highlights & Feature Matrix

| Requirement | Implementation |
|---|---|
| **M1 Auth & Roles** | Argon2 password hashing, PyJWT bearer tokens, public signup strictly forced to `fan`, admin-only `/simulate` (401/403 enforced server-side) |
| **M2 Live Feed & Scoring** | Pure cricket scoring engine (`scoring.py`), wides/no-balls/byes/leg-byes/wickets, monotonic `seq` forever across match cycles |
| **M3 Realtime & Replay** | Native WebSockets, transactional outbox, subscribe-and-buffer zero-gap replay (`/ws?matchId=demo&since=<seq>`), client dedup + exponential backoff |
| **M4 Predictions & Leaderboard** | `0-5`, `6-10`, `11+` buckets; locks when over's first ball is bowled; `UNIQUE` per user/cycle/innings/over; 10 exact / 3 adjacent / 0 otherwise |
| **M5 Fan Chat** | Real-time broadcast, Valkey/Redis Lua sliding-window rate limit (**5 msgs / 10s → 429**), two-stage deterministic + Gemini moderation (**422**) |
| **M6 AI Commentary & Ask** | Async 1-line commentary for every ball (never blocks live feed); grounded Q&A from verified DB stats with numeric fidelity guardrail & honest refusals |
| **M7 Product Quality** | Mobile-first React + TypeScript + **CSS Modules**, skeleton/empty/error states, ARIA live regions, keyboard focus rings, tab navigation |
| **G1 Multi-Instance Hub** | Valkey/Redis Pub/Sub bridge (`compose.yaml --profile scale` launches 2 backend instances sharing live events) |
| **G2 AI Innings Summary** | 3 grounded highlights broadcast automatically when an innings concludes |
| **Bonuses** | Offline-ready PWA scorecard (manifest + SW + snapshot cache), browser wicket alerts, voice "Ask the Match" (Web Speech API) |

## Quick Start (Docker Compose with PostgreSQL + Valkey)

> Valkey is the free, open-source BSD-licensed drop-in fork of Redis (`redis://` wire compatible).

```bash
cp .env.example .env
# Optional: set GEMINI_API_KEY in .env (deterministic fallbacks work if unset)
docker compose -f infrastructure/compose.yaml up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000` (OpenAPI docs at `/docs`)

### Demo Login Credentials

- **Admin login:** `admin@krikbuzz.live` / `AdminStrongPassword123!` (configurable via `.env`)
- **Fan login:** `fan@krikbuzz.live` / `FanPassword123!` (or sign up any new fan account via `/api/auth/signup`)

To run **2 backend instances** verifying G1 multi-instance Pub/Sub scaling:

```bash
docker compose -f infrastructure/compose.yaml --profile scale up --build
```

## Local Development (Without Docker)

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=sqlite:///./krikbuzz_dev.db   # or postgresql+psycopg://...
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Running Tests

```bash
# Backend unit, contract, RBAC, scoring, AI guardrail, replay & 50-client WS test
backend/.venv/bin/pytest backend/tests -v

# Backend lint
backend/.venv/bin/ruff check backend/app backend/tests --ignore E501

# Standalone 50-client load test against a running server
backend/.venv/bin/python backend/scripts/ws_load_test.py --url http://localhost:8000 --clients 50

# Frontend component tests & production build
npm --prefix frontend test
npm --prefix frontend run build
```

## AI Usage Log

- **Runtime AI Providers (`backend/app/services/ai/provider.py`):**
  - **Local primary:** Ollama (`gemma3:1b` default, `qwen3:1.7b` / `llama3.2:1b` configurable via `OLLAMA_MODEL`) for 100% free local inference.
  - **Cloud options:** Groq (`openai/gpt-oss-20b`) and Google Gemini (`gemini-2.5-flash`) via `AI_PROVIDER=groq|gemini|auto`, or optional `GEMINI_FALLBACK=true`.
- **AI Feature Usage & Guardrails:**
  - **Per-ball commentary (`commentary.py`, `ai_worker.py`):** Async bounded queue (`max_output_tokens=35`) that never blocks scoring or WebSocket fan-out; falls back to `deterministic_ball_commentary` if the queue backs up (`qsize > 2`) or times out.
  - **Ask the Match (`ask_match.py`, `text_to_sql.py`):** Uses deterministic intent queries for standard cricket stats, read-only SQL allowlist validation (`validate_safe_select_sql`) for custom questions, out-of-scope refusal (`_EXTERNAL_UNSUPPORTED_KEYWORDS`), and post-generation `is_numerically_grounded()` verification.
  - **Chat moderation (`moderation.py`):** Two-stage filter — instant regex check across English/Hindi/Telugu/Tamil/Kannada slang followed by LLM JSON verdict (HTTP `422` on abuse).
  - **Innings summaries & Strategist (`commentary.py`, `strategist.py`):** Grounded JSON generation with deterministic fallbacks.
- **Development Assistance:** AI coding assistants were used during implementation for scaffolding, test generation, debugging, and documentation review; all endpoints, scoring math, and DB/security guardrails were verified with `pytest` and `vitest`.

## Documentation

- [Architecture Overview & Trade-offs](ARCHITECTURE.md)
- [Complete Architecture & Data Model Blueprint](docs/architecture_and_data_model.md)
- [Database Schema & Hot-Window Pattern](docs/database.md)
- [Architecture & Walkthrough Answers](docs/architecture.md)
- [API & WebSocket Contract](docs/api.md)
