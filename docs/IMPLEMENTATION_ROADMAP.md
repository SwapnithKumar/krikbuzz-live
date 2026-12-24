# Krikbuzz Live — Implementation Roadmap

> **Product Vision:** *Every Match. Every Format. Every Moment. Powered by Cricket Intelligence.*

---

## 1. Prioritized Critical Changes

| Priority | Change | Reason |
|---|---|---|
| **P0** | Fix `no_ball` dismissal validation bug & bowler wicket attribution (`run_out`, `retired_*`, `timed_out`, `obstructing_field`, `hit_ball_twice`) | Correctness against Laws of Cricket. |
| **P0** | Introduce `MatchFormatConfig` + centralized cricket rules engine supporting Test, ODI, T20, T10, The Hundred, First-class, List A, Women's, Youth | Removes hardcoded 6-ball / 20-over / 2-innings assumptions. |
| **P0** | Non-destructive Alembic migration `0003` lifting 2-innings DB constraints and adding series/tournaments, teams, standings, interruptions, structured dismissals, free-hit/penalty/overthrows/shot-zone/pitch-map, advanced predictions, user preferences, and provider sync tables | Enables full platform persistence without dropping existing data. |
| **P0** | Security hardening: add new private tables to `text_to_sql.py` `FORBIDDEN_IDENTIFIERS`, fix `chat_delete` outbox flush, fix `compose.yaml` AI env forwarding | Prevents private data leakage and closes real-time gap. |
| **P1** | Provider-independent cricket data adapter interface + registry + clear `LIVE DATA` / `DEMO SIMULATION` / `HISTORICAL DATA` labeling | Transparent sourcing, extensible real feeds, simulator retained safely. |
| **P1** | Advanced analytics engine (batter, bowler, partnership, phase, matchups, wagon wheel, pitch map, turning points) + format-aware win probability (incl. Test Win/Draw/Loss) | Transforms scoreboard into deep cricket intelligence platform. |
| **P1** | AI Cricket Strategist (evidence-labeled verified stats / calculated insights / model estimates / tactical suggestions) | High-value AI differentiator with zero hallucination. |
| **P1** | Complete UI/UX Redesign (design system, Homepage, Match Centre, multi-innings Scorecard, interactive Wagon Wheel / Pitch Map / Phase / Partnership / FoW charts, Tournament Centre, Player & Team Profiles, Personalized Favorites) | Delivers cohesive, premium sports product experience. |
| **P2** | Advanced fan predictions (next wicket, next boundary, next six, final score range, top scorer, top wicket-taker, match winner) with locking & leaderboard integration | Deepens engagement without gambling/real money. |
| **P2** | Comprehensive test suite expansion (rules edge cases, multi-format integration, realtime, frontend components) & ruff cleanup | Guarantees production-grade stability. |

---

## 2. Comprehensive Cricket Domain Model

```mermaid
erDiagram
    COMPETITION ||--o{ MATCH : hosts
    COMPETITION ||--o{ STANDING : ranks
    TEAM ||--o{ PLAYER : rosters
    TEAM ||--o{ STANDING : appears_in
    MATCH ||--|{ INNINGS : contains
    INNINGS ||--o{ BALL : logs
    MATCH ||--o{ MATCH_INTERRUPTION : tracks
    MATCH ||--o{ PREDICTION : accepts
    MATCH ||--o{ ADVANCED_PREDICTION : accepts
    MATCH ||--o{ CHAT_MESSAGE : hosts
    USER ||--o{ PREDICTION : submits
    USER ||--o{ ADVANCED_PREDICTION : submits
    USER ||--o| USER_PREFERENCE : owns
    BALL ||--o| AI_COMMENTARY : explains
    INNINGS ||--o| INNINGS_SUMMARY : summarizes
```

### Core Configuration: `MatchFormatConfig`
- `format_type`: `TEST | ODI | T20 | T10 | HUNDRED | FIRST_CLASS | LIST_A | WOMENS_T20 | WOMENS_ODI | YOUTH_T20 | CUSTOM`
- `category`: `international | franchise | domestic | womens | youth`
- `innings_per_team`: `1` (limited overs) or `2` (Test/First-class)
- `maximum_overs`: `int | None` (`None` for unlimited overs like Test; `20` for T20; `50` for ODI; `10` for T10; `20` five-ball sets = `100` balls for The Hundred)
- `balls_per_over`: `6` (conventional) or `5` (The Hundred)
- `max_legal_balls_per_innings`: explicit cap (`100` for The Hundred, `120` for T20, `300` for ODI, `None` for Test)
- `maximum_match_days`: `1..5`
- `follow_on_enabled`, `follow_on_deficit`: e.g., `200` (5-day Test), `150` (4-day First-class)
- `declaration_enabled`, `forfeit_enabled`
- `powerplay_rules`: list of `{name, start_over, end_over, max_fielders_outside}`
- `bowling_limit_rules`: `{max_overs_per_bowler, consecutive_overs_allowed}`
- `tie_break_rules`: `{super_over_enabled, max_super_overs, allow_draw, allow_tie}`
- `extra_run_rules`: `{wide_runs, no_ball_runs, free_hit_on_no_ball, free_hit_on_waist_high}`
- `competition_specific_rules`: `{impact_player_enabled, strategic_timeout_overs, drs_reviews_per_innings, sessions_per_day}`

### Structured Dismissal Representation
- `dismissal_type`: `bowled | caught | caught_and_bowled | lbw | run_out | stumped | hit_wicket | retired_hurt | retired_out | timed_out | obstructing_field | hit_ball_twice | handled_ball`
- `dismissed_batter_id`, `dismissed_batter`
- `bowler_credited`: derived centrally by rules engine (`False` for `run_out`, `retired_hurt`, `retired_out`, `timed_out`, `obstructing_field`, `hit_ball_twice`, `handled_ball`)
- `counts_as_wicket`: derived centrally (`False` for `retired_hurt`, allowing batter return!)
- `fielder_id`, `fielder_name`
- `review_outcome`: `None | upheld | overturned | umpires_call`

---

## 3. Information Architecture & UI/UX Structure

```
Top Navigation Header (sticky, broadcast identity, theme toggle, language selector, auth, search trigger)
 ├── Live Match Ticker (compact horizontal strip across live & active matches with data-source indicator)
 └── Primary Routes (history-API SPA, backward-compatible with /match/:id)
      ├── /               → Homepage
      │                     • Featured Live Match Hero (live score, win prob bar, quick open)
      │                     • Match Filters (All / Live / Upcoming / Completed + Format chips + Search)
      │                     • Live, Upcoming & Completed Match Grids (with DEMO / LIVE / HIST badges)
      │                     • International / Franchise / Domestic / Women's / Youth spotlight
      │                     • Tournament Highlights & Standings Snapshot
      │                     • Popular Teams & Players
      │                     • AI Intelligence Insights Strip
      │                     • Personalized Favorites Section
      ├── /match/:id      → Match Centre
      │                     • Match Masthead (Competition, Match #, Format, Data Source, Venue, Toss, Status/Result/DLS/Day-Session)
      │                     • Dominant Scoreboard (Multi-innings scores, Lead/Deficit for Test, CRR/RRR/Proj, Win Prob / Test Prob bar, Crease, Partnership, Over Ribbon)
      │                     • Tabs: Overview | Scorecard | Commentary | Statistics | Graphs | Squads | AI Insights | Fan Zone | Info
      │                     • Desktop: Dominant main content column + focused contextual right rail (Quick Stats / Live Chase / Fan Zone)
      │                     • Mobile: Compact score header + horizontal scrollable tab bar + zero overflow
      ├── /tournaments    → Tournament Centre (series/tournaments, fixtures, results, NRR points table, playoff bracket, leaderboards, qualification scenarios)
      ├── /teams          → Teams Directory & /teams/:id Team Profile (squad, recent form, results, stats, H2H)
      ├── /players        → Players Directory & /players/:id Player Profile (bio/role, format stats, recent performances, match history)
      └── /favorites      → Personalized Dashboard (followed teams, players, matches, reminders, notification prefs)
```

---

## 4. Phased Delivery Plan

| Phase | Modules Affected | Complexity | Acceptance Criteria |
|---|---|---|---|
| **Phase 1: Audit & Stabilization** | `docs/IMPLEMENTATION_AUDIT.md`, `docs/IMPLEMENTATION_ROADMAP.md` | Low | Audit & roadmap complete; baseline tests & build verified. |
| **Phase 2: Cricket Domain Expansion** | `backend/app/services/formats.py`, `scoring.py`, `dls.py`, `tests/test_cricket_rules.py` | High | All 10+ format presets, fixed `no_ball` & bowler attribution bugs, structured dismissals, penalty/overthrows/dead-ball/free-hit, Test follow-on/declaration/forfeit/session, Super Over, DLS calculator; 40+ rule tests pass. |
| **Phase 3: DB Migration, Data Platform & Providers** | `alembic/versions/0003_*.py`, `models/entities.py`, `services/providers/*`, `services/tournaments.py`, `services/rosters.py`, `db/seed.py`, `api/platform.py` | High | Migration upgrades cleanly preserving existing rows; multi-format seed (Live T20, Live ODI, Live Test, Upcoming The Hundred, Completed T20); tournaments/NRR standings, teams, players, provider status & sync; `LIVE DATA`/`DEMO SIMULATION`/`HISTORICAL DATA` badges. |
| **Phase 4: Advanced Analytics & Win Probability** | `backend/app/services/analytics.py`, `win_prob.py`, `match_engine.py`, `api/matches.py` | High | Format-aware analytics endpoint (batter/bowler/partnership/phase/matchups/wagon wheel/pitch map/turning points), Test 3-outcome probability model, multi-innings scorecard with structured dismissals & maidens. |
| **Phase 5: AI Cricket Strategist** | `backend/app/services/ai/strategist.py`, `ask_match.py`, `text_to_sql.py`, `api/ask.py` | Medium | Structured strategy insights separating verified stats / calculated insights / estimates / tactical suggestions; `FORBIDDEN_IDENTIFIERS` updated for private tables; deterministic fallback works offline. |
| **Phase 6: Fan Experience & Personalization** | `backend/app/services/predictions_ext.py`, `api/predictions.py`, `api/preferences.py`, `api/chat.py` | Medium | Advanced prediction markets (next wicket, boundary, six, score range, match winner, top scorer/bowler), locking & scoring, leaderboard integration, favorites/followed matches/notification prefs API, instant `chat_delete` broadcast. |
| **Phase 7: Complete UI/UX Redesign** | `frontend/src/styles/variables.css`, `src/app/App.tsx`, `src/components/*` (CSS Modules, co-located tests) | Very High | Cohesive broadcast design system, top nav + live ticker, redesigned Homepage, Match Centre with 9 tabs, multi-innings Scoreboard & Scorecard, interactive Wagon Wheel / Pitch Map / Manhattan / Worm / Partnership / FoW / Phase charts, AI Strategist UI, Tournament Centre, Team & Player Profiles, Personalization & Favorites, responsive mobile UX, full theme & i18n support. |
| **Phase 8: Validation & Delivery** | Backend pytest + ruff, Frontend vitest + `tsc -b && vite build`, `compose.yaml`, docs | Medium | All backend & frontend tests pass; production build succeeds; zero regressions on existing API contracts; clear summary of completed features and honest remaining limitations. |
