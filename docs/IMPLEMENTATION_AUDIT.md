# Krikbuzz Live — Complete Implementation Audit

> **Audit Date:** 2026-12-21  
> **Repository:** `/home/swapnith-kumar/Documents/Projects/krikbuzz-live`  
> **Scope:** Full frontend, backend, database schema & migrations, scoring engine, simulator, WebSocket/outbox real-time pipeline, AI subsystem, security, tests, lint, and infrastructure.

---

## 1. Baseline Verification Results

| Check | Status | Details |
|---|---|---|
| Backend tests (`.venv/bin/pytest -v`) | **PASS (26/26)** | 1 Starlette deprecation warning (`httpx2`). Covers API contracts, scoring rules, RBAC, predictions, chat moderation, AI grounding, WS replay, and 50-client WS fan-out. |
| Backend lint (`.venv/bin/ruff check .`) | **FAIL (105 issues)** | Mostly `E501` line length (>100 chars) and 3 auto-fixable `I001` import sorting issues. |
| Frontend tests (`npm test`) | **PASS (7 files / 11 tests)** | Covers `BallFeed`, `Leaderboard`, `Prediction`, `AskMatch`, `Scoreboard`, `MatchesHome`, `FanChat`. Missing tests for `Scorecard`, `MatchCharts`, `Squads`, `MatchInfoTab`, theme/i18n switching, navigation. |
| Frontend production build (`npm run build`) | **PASS** | `tsc -b && vite build` clean (`dist/assets/index-*.js` 287.91 kB gzip 89.04 kB, CSS 49.81 kB gzip 9.59 kB). |
| Git status | **No commits yet** | All existing files staged on `main`. |

---

## 2. Existing Architecture Summary

- **Frontend:** React 18, TypeScript 5.7, Vite 6, CSS Modules, TanStack Query v5, native WebSocket (`useMatchStream`), Lucide icons, Vitest + Testing Library.
  - Organized under `src/app/`, `src/components/`, `src/features/`, `src/hooks/`, `src/i18n/`, `src/services/`, `src/styles/`, `src/types/`, `src/utils/`.
  - Supports dark/light theme via CSS variables (`variables.css`) and 5 languages (`en`, `hi`, `te`, `ta`, `kn`).
  - Has PWA manifest (`manifest.webmanifest`), service worker (`sw.js`), and localStorage offline snapshot/scorecard caching (`services/offline.ts`).
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, Argon2 + PyJWT, Redis/Valkey async (`redis.asyncio`), httpx for LLM REST calls.
  - Modular monolith: `api/`, `core/`, `db/`, `models/`, `realtime/`, `schemas/`, `services/`, `services/ai/`, `workers/`.
  - Transactional outbox (`OutboxEvent` + `OutboxPublisher`) guarantees durability before Redis Pub/Sub / in-memory fallback fan-out.
  - Valkey/Redis Streams hot-window replay (`MAXLEN ~ 300`) with PostgreSQL unbounded fallback on `/ws?matchId=...&since=...`.
  - Async `AIWorker` bounded queue ensures commentary & innings summary generation never blocks scoring or WebSocket delivery.
- **Database:** Normalized tables in `0001_initial_schema.py` and `0002_cricbuzz_rich_schema.py`: `users`, `players`, `matches`, `innings`, `balls`, `predictions`, `chat_messages`, `ai_commentaries`, `innings_summaries`, `outbox_events`.
- **AI:** Provider-switchable (`auto` | `groq` | `gemini` | `none`) with deterministic fallbacks for ball commentary, innings summary, multilingual chat moderation, and Ask the Match (intent fast-path + safe read-only Text-to-SQL).

---

## 3. Verified Working Functionality

1. Match listing (`GET /api/matches`) with client-side All / Live / Upcoming / Completed tabs and search.
2. Live scoreboard with 1st/2nd innings rows, CRR/RRR/projected score, win probability bar, crease & partnership ribbon, grouped recent over balls, share copy, and browser wicket notifications.
3. Ball-by-ball feed with AI/deterministic commentary and innings summary cards.
4. Full batting/bowling scorecard with extras, powerplay summary, did-not-bat, and fall-of-wickets.
5. Manhattan & Worm SVG graphs + run-source composition bar.
6. Squads tab with jersey numbers and roles; Info tab with toss/venue/POTM metadata.
7. Over-by-over fan predictions (`0-5`, `6-10`, `11+`) with locking, duplicate protection, atomic settlement, and leaderboard (`10` exact / `3` adjacent / `0` miss).
8. Real-time fan chat with rate limiting (5 msgs / 10s), two-stage multilingual moderation, and admin soft-delete.
9. Ask the Match with intent classification, numeric grounding guardrail, multilingual response, and safe read-only Text-to-SQL validator.
10. Auth (signup always forces `role="fan"`, Argon2 hashing, JWT Bearer auth, admin-only `/simulate` and `DELETE /chat`).
11. WebSocket reconnection with monotonic `seq` deduplication and zero-gap replay across cycle rollovers.
12. Theme switching (dark Broadcast Slate / light Cricbuzz Daylight), 5-language i18n, and offline caching.

---

## 4. Known Defects & Bugs

| Severity | Location | Issue |
|---|---|---|
| **High** | `backend/app/services/scoring.py` (L51-65) | **Invalid no-ball wicket bug:** Outer `if` checks `wicket_type not in {"run_out", "stumped", "hit_wicket"}`, so `stumped` and `hit_wicket` bypass the inner `no_ball` validation. Per Laws of Cricket, neither `stumped` nor `hit_wicket` is valid off a no-ball. |
| **High** | `backend/app/services/match_engine.py` (L806) | **Bowler wicket attribution bug:** Only `run_out` is excluded from bowler wickets. `retired_hurt`, `retired_out`, `timed_out`, `obstructing_field`, `hit_ball_twice`, and `handled_ball` must NOT be credited to the bowler. |
| **High** | `backend/app/models/entities.py` (L84, L122) | **Hardcoded 2-innings constraint:** `CheckConstraint("current_innings IN (1, 2)")` and `innings_number IN (1, 2)` block Test and First-class 3rd/4th innings and Super Overs. |
| **High** | `backend/app/schemas/contracts.py` (L164) | **Hardcoded prediction bounds:** `PredictionCreateRequest` limits `innings` to `1..2` and `over` to `1..20`, breaking ODI (50 overs), Test (4 innings, 90+ overs), and T10. |
| **Medium** | `backend/app/services/match_engine.py` | **T20-only analytics assumptions:** `derive_crease_state`, `get_previous_over_summary`, `compute_win_probability`, `compute_projected_score`, and `powerplay` hardcode 6-ball overs, 6-over powerplays, and T20 par scoring rates (`8.4` RPO / `8.2` RRR). |
| **Medium** | `backend/app/api/chat.py` (L120-154) | **Delayed chat delete broadcast:** `soft_delete_chat_message` inserts an `OutboxEvent` without triggering `outbox.flush_pending()` or `outbox.trigger()`, unlike `post_chat`. |
| **Medium** | `infrastructure/compose.yaml` | **Missing AI env forwarding:** `compose.yaml` forwards `GEMINI_API_KEY` but omits `AI_PROVIDER`, `GROQ_API_KEY`, and `GROQ_MODEL`, and references `../.env.example` as `env_file`. |
| **Medium** | `frontend/src/components/Scoreboard/Scoreboard.tsx` & `Scorecard.tsx` | **2-innings UI assumption:** Hardcodes `1st Inn` / `2nd Inn` labels and `view: "all" | 1 | 2`, preventing multi-innings Test / Super Over display. |
| **Low** | Backend codebase | **105 Ruff lint errors** (mostly line length and unsorted imports). |
| **Low** | `backend/app/db/seed.py` | **Limited demo coverage:** Only 2 T20 matches seeded; no Test, ODI, T10, The Hundred, or completed match, and no explicit `DEMO SIMULATION` / `LIVE DATA` / `HISTORICAL DATA` data-source distinction. |

---

## 5. Unsupported Cricket Rules & Domain Scenarios

- **Formats missing rules engine:** No `MatchFormatConfig` for Test (5 days, 4 innings, follow-on, declaration, forfeit, sessions, lead/deficit, draw/innings win), ODI (50 overs, 3 powerplays, 10-over bowler max), T10, The Hundred (5-ball sets / 100 balls), First-class, List A, Women's, Youth, or configurable custom formats.
- **Delivery events missing:** Penalty runs, overthrows, boundary overthrows, dead ball, free-hit tracking (and free-hit dismissal restrictions), shot wagon-wheel coordinates/zone, pitch line/length map.
- **Dismissal types missing:** Structured dismissal object (`dismissed_player_id`, `type`, `bowler_credited`, `fielder_id`/`fielder_name`, `review_outcome`), `caught_and_bowled`, `retired_hurt` (with batter return), `retired_out`, `timed_out`, `obstructing_field`, `hit_ball_twice`, `handled_ball` (historical compatibility).
- **Match situations missing:** Rain interruptions, DLS / reduced overs / revised targets, abandonment / no result, innings declarations, follow-on enforcement, forfeited innings, Super Overs & chained Super Overs, Impact Player / substitute player tracking, strategic timeouts, toss-less / multi-day session progression.
- **Win probability:** No Test match result probability model (Win A / Draw / Win B) factoring lead/deficit, wickets, overs/days remaining, and innings remaining.

---

## 6. Missing Database & API Capabilities

### Missing Database Tables / Columns
- `competitions` / `series` / `tournaments` (format config, season, category, standings rules, data source)
- `teams` (canonical team metadata, code, color, region, category, logo/crest meta)
- `tournament_standings` (played, won, lost, tied, no_result, drawn, points, net_run_rate, group_name)
- `match_interruptions` (type: rain/bad_light/timeout/dls, start/end, overs lost, revised overs/target, note)
- `match_squad_members` (playing_xi, substitute, impact_player, captain, wicket_keeper, injured/retired_hurt)
- `player_career_stats` (or real computed aggregation from persisted matches/balls with clear source flag)
- `user_preferences` / `user_favorites` (followed teams, players, matches, reminders, notification prefs)
- `advanced_predictions` (next wicket, next boundary, next six, final score range, top scorer, top wicket-taker, match winner, milestones)
- `provider_sync_status` (external cricket data provider health, last sync, mode)
- `matches` extensions: `series_id`, `data_source`, `format_config` (JSON), `match_number`, `match_date`, `max_days`, `current_day`, `current_session`, `follow_on_enforced`, `dls_applied`, `revised_target`, `revised_overs`, `weather_note`, `super_over_count`, `tie_break_state`, `winner_team`, `result_type`.
- `innings` extensions: `innings_type` (`regular` | `super_over`), `is_declared`, `is_forfeited`, `is_follow_on`, `declaration_reason`, `max_balls`, `day_number`, `session_number`.
- `balls` extensions: `is_free_hit`, `is_dead_ball`, `penalty_runs`, `overthrows`, `fielder_id`, `fielder_name`, `bowler_credited`, `review_outcome`, `shot_zone`, `shot_angle`, `shot_distance`, `pitch_line`, `pitch_length`, `phase`.

### Missing API Endpoints
- `GET /api/formats` — available configurable format definitions (`MatchFormatConfig`)
- `GET /api/tournaments` & `GET /api/tournaments/{id}` — tournaments, fixtures, results, points table (NRR), leaderboards, qualification scenarios
- `GET /api/teams` & `GET /api/teams/{id}` — team profile, squad, recent form, head-to-head
- `GET /api/players` & `GET /api/players/{id}` — player profile, role, format-wise match stats computed from DB
- `GET /api/matches/{id}/analytics` — deep batter/bowler/partnership/phase/wagon-wheel/pitch-map/turning-points/matchups analytics
- `POST /api/matches/{id}/strategist` (or expanded `/ask`) — structured AI Cricket Strategist response separating verified stats, calculated insights, estimates, and tactical suggestions
- `GET /api/matches/{id}/interruptions` & admin `POST /api/matches/{id}/interruptions` / `POST /api/matches/{id}/control` (declaration, follow-on, DLS target revision, abandon/no-result, super over)
- `GET /api/matches/{id}/predictions/markets` & `POST /api/matches/{id}/predictions/markets` — advanced prediction markets
- `GET /api/providers/status` — data provider registry status (`LIVE DATA` / `DEMO SIMULATION` / `HISTORICAL DATA`)
- `GET/PUT /api/me/preferences` — favorite teams, players, followed matches, notification prefs (auth-gated)

---

## 7. UI/UX Deficiencies

1. **Homepage (`MatchesHome`):** Too minimal — lacks live match ticker, featured live hero match, format/competition sections, tournament highlights, popular teams/players, AI insights strip, data-source badges, and personalized favorites.
2. **Match Centre Navigation & Layout:** Uses generic `LeftTab` / `RightTab` boxes; no dedicated top-level routes/views for **Home**, **Tournaments**, **Teams**, **Players**, **Favorites/Personal**; match centre lacks dedicated **Overview**, **Statistics**, **AI Insights**, and **Fan Zone** tabs.
3. **Analytics Visualizations:** Missing interactive Wagon Wheel, Pitch Map, Partnership comparison chart, Fall-of-Wickets chart, Phase-wise comparison (Powerplay / Middle / Death), and Batter vs Bowler matchup matrix.
4. **Scorecard:** Does not support 3rd/4th innings (Test), Super Overs, structured dismissal text (`c Fielder b Bowler`, `lbw b Bowler`, `run out (Fielder)`, `retired hurt`), maidens, dot balls, wides/no-balls per bowler, or innings declaration/forfeit tags.
5. **AI Strategist UX:** Current `AskMatch` is a plain Q&A input without clear visual separation between *Verified Stats*, *Calculated Insights*, *Model Estimates*, and *Tactical Suggestions*.
6. **Fan Zone:** Over prediction is basic; lacks optional advanced market predictions (next wicket, next boundary, next six, score range, match winner, top scorer/bowler).
7. **Component organization:** Components live flat inside `src/components/` instead of feature-domain modules with co-located hooks/types where appropriate.

---

## 8. Performance & Security Review

### Security
- **Verified Good:** Public signup silently ignores client-supplied `role` (`extra="ignore"`). Argon2 password hashing. Admin endpoints enforce `require_admin`. `text_to_sql.py` has strong multi-layer defense (allowlist, forbidden identifiers including `users`/`user_id`/`chat_messages`/`outbox_events`, comment/multi-statement blocking, read-only SQLite URI / PG transaction read-only + timeout).
- **Must Maintain/Harden:**
  - Add any newly created user-private tables (`user_preferences`, `user_favorites`, `advanced_predictions`, `notifications`) to `FORBIDDEN_IDENTIFIERS` in `text_to_sql.py`.
  - Keep `provider_sync_status` and provider API keys strictly server-side; never expose API keys to frontend.
  - Validate `match_id` and user inputs with Pydantic on all new endpoints.
  - Ensure `chat_delete` triggers immediate outbox flush.

### Performance
- Add DB indexes on `balls(match_id, cycle, innings_number, striker)`, `balls(match_id, cycle, innings_number, bowler)`, `balls(striker_id)`, `balls(bowler_id)`, `matches(status, format, series_id)`, `tournament_standings(tournament_id, group_name)`.
- Keep analytics computation fast on persisted ball rows (single pass aggregation per innings) and cache read-heavy snapshots where appropriate.
- Lazy-load secondary views (Tournaments, Profiles, Analytics charts) or keep bundle lean and modular.

---

## 9. Recommended Implementation Sequence

1. **Cricket Domain Core** — `MatchFormatConfig` + format presets (Test, ODI, T20, T10, The Hundred, First-class, List A, Women's, Youth), fixed validation bugs, structured dismissals, penalty/overthrows/dead-ball/free-hit, bowler attribution, DLS helper, multi-innings/declaration/follow-on/super-over lifecycle, unit tests.
2. **Database Migration & Multi-Format Data Platform** — Non-destructive Alembic migration `0003_comprehensive_cricket_platform.py`, normalized Team/Tournament/Standings/Interruption/Preference/AdvancedPrediction tables, provider adapter interface + registry (`DEMO SIMULATION` vs `LIVE DATA` vs `HISTORICAL DATA`), richer multi-format seed data (Live T20, Live ODI, Live Test Day 3, Upcoming The Hundred, Completed T20).
3. **Deep Analytics & Win Probability Engine** — Single-pass backend analytics service (batter/bowler/partnership/phase/matchup/wagon-wheel/pitch-map/turning-points), Test win/draw/loss probability model + format-aware limited-overs model.
4. **AI Cricket Strategist & Fan Experience** — Upgrade Ask the Match into AI Cricket Strategist with typed evidence blocks (`verified_stats`, `calculated_insights`, `model_estimates`, `tactical_suggestions`), advanced prediction markets with locking/settlement, personalization API (`favorites`, `followed matches`, `notification prefs`).
5. **Design System & Complete UI/UX Redesign** — Enhanced tokens, cohesive navigation header (Home / Matches / Tournaments / Teams / Players / Favorites), redesigned Homepage (live ticker, featured hero, format/competition sections, AI insights strip, popular teams/players, favorites), redesigned Match Centre (Overview, Commentary, Scorecard, Statistics, Graphs/Visualizations, Squads, AI Insights, Fan Zone, Info), interactive SVG Wagon Wheel, Pitch Map, Partnership & FoW & Phase charts, Test & multi-innings Scorecard/Scoreboard, Tournament Centre (NRR points table, brackets/qualification scenarios), Player & Team Profiles.
6. **Hardening & Verification** — Expanded backend unit/integration/realtime tests, frontend component/interaction tests, ruff cleanup on touched modules, full `tsc -b && vite build`, documentation updates.
