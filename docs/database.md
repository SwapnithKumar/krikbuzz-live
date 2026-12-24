# Krikbuzz Live — Database Schema & Hot-Window Architecture

PostgreSQL is the durable **source of truth**. Valkey (free open-source drop-in for Redis) accelerates high-frequency reads and reconnects via a **Stream hot window (`XADD match:{id}:balls MAXLEN ~ 300`)** and cached scoreboard snapshots.

## Tables (Migrations `0001` + `0002`)

| Table | Key Columns | Constraints & Indexes |
|---|---|---|
| `users` | `id`, `name`, `email`, `password_hash`, `role`, `avatar_url`, `created_at`, `updated_at` | `UNIQUE(email)`, `CHECK(role IN ('fan','admin'))`, `ix_users_email` |
| `players` | `id`, `name`, `short_name`, `team`, `role`, `jersey_number`, `avatar_url`, `created_at` | `UNIQUE(team, name)`, `CHECK(role IN ('batter','bowler','all_rounder','wicket_keeper'))`, `ix_players_team` |
| `matches` | `id`, `name`, `series_name`, `venue`, `format`, `team_a`, `team_b`, `toss_winner`, `toss_decision`, `result_text`, `player_of_match_id`, `player_of_match_name`, `status`, `current_innings`, `current_cycle`, `overs_per_innings`, `last_seq` | `CHECK(format IN ('T20','ODI','TEST'))`, `CHECK(toss_decision IN ('bat','bowl'))`, `FK player_of_match_id → players.id` |
| `innings` | `id`, `match_id`, `cycle`, `innings_number`, `batting_team`, `bowling_team`, `total_runs`, `wickets`, `legal_balls`, `target`, `status` | `UNIQUE(match_id, cycle, innings_number)`, `ix_innings_match_cycle` |
| `balls` | `id`, `match_id`, `innings_id`, `seq`, `cycle`, `innings_number`, `over_number`, `ball_number`, `batter_runs`, `extras`, `total_runs`, `extra_type`, `is_legal`, `wicket`, `wicket_type`, `dismissed_batter_id`, `dismissed_batter`, `striker_id`, `striker`, `non_striker_id`, `non_striker`, `bowler_id`, `bowler`, `event_tag`, `image_url`, `score_*` | `UNIQUE(match_id, seq)`, `ix_balls_match_seq`, `ix_balls_match_cycle_innings_over`, `CHECK(event_tag IN (...))` |
| `predictions` | `id`, `user_id`, `match_id`, `cycle`, `innings`, `over_number`, `bucket`, `actual_runs`, `actual_bucket`, `points`, `status` | `UNIQUE(user_id, match_id, cycle, innings, over_number)`, `ix_predictions_settlement`, `ix_predictions_leaderboard` |
| `chat_messages` | `id`, `user_id`, `user_name`, `user_avatar_url`, `match_id`, `text`, `moderation_status`, `deleted_at`, `created_at` | `ix_chat_match_created` (queries filter `deleted_at IS NULL`) |
| `ai_commentaries` | `id`, `match_id`, `ball_id`, `ball_seq`, `commentary`, `provider`, `status`, `created_at` | `UNIQUE(ball_id)`, `ix_commentary_match_created` |
| `innings_summaries` | `id`, `match_id`, `cycle`, `innings_number`, `batting_team`, `headline`, `highlights`, `top_scorer_*`, `top_bowler_*`, `player_of_innings_name`, `hero_image_url`, `provider` | `UNIQUE(match_id, cycle, innings_number)`, `ix_innings_summary_match` |
| `outbox_events` | `id`, `aggregate_id`, `event_type`, `payload`, `created_at`, `published_at`, `retry_count` | `ix_outbox_unpublished` |

## Write-Once, Read-From-RAM (Cricbuzz Pattern)

- **Write path:** Each delivery commits once to PostgreSQL (ACID tx with outbox + prediction settlement), then `OutboxPublisher` executes `XADD match:{id}:balls MAXLEN ~ 300` and `PUBLISH match:{id}:events`.
- **Read / reconnect path:** `/ws?matchId=<id>&since=<seq>` and `GET /api/matches/:id/balls?since=<seq>` check the Valkey/Redis hot-window stream **first**; only if `since` is older than the oldest buffered event do they fall back to PostgreSQL (`ix_balls_match_seq`).
