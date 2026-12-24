import { Bell, Star, Trash2 } from "lucide-react";
import type { MatchInfo, UserPreferences } from "../../types";
import { DataSourceBadge, StatusBadge, Switch, TeamBadge } from "../shared";
import styles from "./FavoritesDashboard.module.css";

export interface FavoritesDashboardProps {
  prefs: UserPreferences;
  matches: MatchInfo[];
  isSignedIn: boolean;
  onUpdatePrefs: (next: UserPreferences) => void;
  onOpenMatch: (matchId: string) => void;
  onOpenPlayer: (playerId: string) => void;
  onRequireAuth: () => void;
}

export function FavoritesDashboard({
  prefs,
  matches,
  isSignedIn,
  onUpdatePrefs,
  onOpenMatch,
  onOpenPlayer,
  onRequireAuth,
}: FavoritesDashboardProps) {
  const followedMatches = matches.filter((m) => prefs.followed_matches.includes(m.id));
  const favoriteTeamMatches = matches.filter(
    (m) => prefs.favorite_teams.includes(m.team_a) || prefs.favorite_teams.includes(m.team_b),
  );

  return (
    <section className={styles.page} aria-label="Personalized favorites dashboard">
      <div className={styles.header}>
        <div>
          <h1 className={styles.title}>
            <Star size={22} aria-hidden="true" /> Your Cricket Feed
          </h1>
          <p className={styles.sub}>
            {isSignedIn
              ? "Synced to your account across devices."
              : "Saved locally in this browser. Sign in to sync your favorites across devices."}
          </p>
        </div>
        {!isSignedIn && (
          <button type="button" className={styles.signInBtn} onClick={onRequireAuth}>
            Sign In to Sync
          </button>
        )}
      </div>

      <div className={styles.grid}>
        <div className={styles.panel}>
          <h2>Favorite Teams ({prefs.favorite_teams.length})</h2>
          {prefs.favorite_teams.length === 0 ? (
            <p className={styles.empty}>No favorite teams yet. Visit Teams to follow your sides.</p>
          ) : (
            <div className={styles.chipList}>
              {prefs.favorite_teams.map((tm) => (
                <span key={tm} className={styles.chip}>
                  <TeamBadge teamName={tm} size="sm" />
                  <span>{tm}</span>
                  <button
                    type="button"
                    aria-label={`Remove ${tm}`}
                    onClick={() =>
                      onUpdatePrefs({
                        ...prefs,
                        favorite_teams: prefs.favorite_teams.filter((x) => x !== tm),
                      })
                    }
                  >
                    <Trash2 size={12} />
                  </button>
                </span>
              ))}
            </div>
          )}

          <h2 className={styles.spacer}>Favorite Players ({prefs.favorite_players.length})</h2>
          {prefs.favorite_players.length === 0 ? (
            <p className={styles.empty}>No favorite players yet. Visit Players to star your favorites.</p>
          ) : (
            <div className={styles.chipList}>
              {prefs.favorite_players.map((pid) => (
                <span key={pid} className={styles.chip}>
                  <button
                    type="button"
                    className={styles.linkBtn}
                    onClick={() => onOpenPlayer(pid)}
                  >
                    {pid}
                  </button>
                  <button
                    type="button"
                    aria-label={`Remove ${pid}`}
                    onClick={() =>
                      onUpdatePrefs({
                        ...prefs,
                        favorite_players: prefs.favorite_players.filter((x) => x !== pid),
                      })
                    }
                  >
                    <Trash2 size={12} />
                  </button>
                </span>
              ))}
            </div>
          )}
        </div>

        <div className={styles.panel}>
          <h2>
            <Bell size={16} aria-hidden="true" /> Notification Preferences
          </h2>
          <div className={styles.toggleList}>
            {(
              [
                ["notify_wickets", "Wicket Alerts", "Notify immediately when a wicket falls."],
                ["notify_milestones", "Milestones (50 / 100 / 5w)", "Celebrate major batting & bowling milestones."],
                ["notify_toss", "Toss Updates", "Alert when toss decision is confirmed."],
                ["notify_match_start", "Match Start Reminders", "Remind before followed fixtures begin."],
              ] as const
            ).map(([key, label, desc]) => (
              <div key={key} className={styles.toggleRow}>
                <div>
                  <strong>{label}</strong>
                  <p>{desc}</p>
                </div>
                <Switch
                  ariaLabel={label}
                  checked={prefs[key]}
                  onChange={(next) => onUpdatePrefs({ ...prefs, [key]: next })}
                />
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className={styles.panel}>
        <h2>Followed Matches &amp; Team Fixtures</h2>
        {followedMatches.length === 0 && favoriteTeamMatches.length === 0 ? (
          <p className={styles.empty}>Follow a match or favorite a team to build your personal match feed.</p>
        ) : (
          <div className={styles.matchGrid}>
            {Array.from(new Map([...followedMatches, ...favoriteTeamMatches].map((m) => [m.id, m])).values()).map(
              (m) => (
                <button
                  key={m.id}
                  type="button"
                  className={styles.matchCard}
                  onClick={() => onOpenMatch(m.id)}
                >
                  <div className={styles.cardTop}>
                    <StatusBadge status={m.status} />
                    <DataSourceBadge source={m.data_source} compact />
                  </div>
                  <strong>{m.name}</strong>
                  <span className={styles.sub}>
                    {m.batting_team} {m.score.runs}/{m.score.wickets} ({m.score.overs})
                  </span>
                </button>
              ),
            )}
          </div>
        )}
      </div>
    </section>
  );
}
