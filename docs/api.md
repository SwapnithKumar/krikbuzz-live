# Krikbuzz Live — API & WebSocket Contract

## Base Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/health` | Public | Exact contract `{"status":"ok"}` |
| `GET` | `/api/health/ready` | Public | DB, Valkey/Redis Pub/Sub, AI provider, WS client count |
| `POST` | `/api/auth/signup` | Public | Always creates role=`fan` (ignores any client `role` field) |
| `POST` | `/api/auth/login` | Public | Returns `{ token, user }` (Argon2 + JWT) |
| `GET` | `/api/auth/me` | Bearer | Current authenticated user |
| `GET` | `/api/matches` | Public | List matches with live score, cycle, over, `next_predictable_over` |
| `GET` | `/api/matches/:id` | Public | Single match detail (series, venue, format, toss, POTM, result) |
| `GET` | `/api/matches/:id/players` | Public | Normalized player squads with roles, jerseys, avatar URLs |
| `GET` | `/api/matches/:id/balls?since=<seq>` | Public | All persisted balls with `seq > since` (hot-stream RAM cache + DB fallback) |
| `DELETE` | `/api/matches/:id/chat/:message_id` | Admin | Soft-delete chat message (`deleted_at` timestamp) |
| `GET` | `/api/matches/:id/scorecard` | Public | Full batting, bowling, extras & fall-of-wickets computed from `balls` |
| `GET` | `/api/matches/:id/commentary` | Public | Recent AI ball commentaries & innings summaries |
| `POST` | `/api/matches/:id/predictions` | Bearer | `{ innings, over, bucket }` (`0-5`, `6-10`, `11+`); 409 if locked/duplicate |
| `GET` | `/api/matches/:id/predictions/me` | Bearer | Personal prediction history, points, exact hits |
| `GET` | `/api/matches/:id/leaderboard` | Public | Ranked fan standings |
| `GET` | `/api/matches/:id/chat` | Public | Recent moderated chat history |
| `POST` | `/api/matches/:id/chat` | Bearer | Rate limit 5/10s (429 + `Retry-After`); AI moderation (422 if abusive) |
| `POST` | `/api/matches/:id/ask` | Bearer | Grounded Q&A `{ question }` → `{ answer, intent, grounded, provider }` |
| `POST` | `/api/matches/:id/simulate` | Admin | Generates delivery(ies); 401 unauth, 403 fan |

## WebSocket

```text
WS /ws?matchId=<id>&since=<seq>
```

- When `since` is passed, replays **every** persisted ball with `seq > since` in strict ascending order before delivering live buffered events (zero gap, deduplicated by `seq`).
- When `since` is omitted, sends an initial `snapshot` frame (match + last 20 balls + `last_seq`), then live events.
- Event types: `ball`, `commentary`, `chat`, `leaderboard_update`, `match_status`, `innings_summary`, `pong`.
