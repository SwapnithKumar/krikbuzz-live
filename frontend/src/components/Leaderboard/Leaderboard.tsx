import { Trophy } from "lucide-react";
import type { LeaderboardEntry } from "../../types";
import styles from "./Leaderboard.module.css";

export interface LeaderboardProps {
  entries: LeaderboardEntry[];
  loading?: boolean;
  currentUserId?: string | null;
}

export function Leaderboard({ entries, loading = false, currentUserId }: LeaderboardProps) {
  return (
    <section className={styles.card} aria-label="Prediction leaderboard">
      <header className={styles.header}>
        <h2 className={styles.title}>
          <Trophy size={17} aria-hidden="true" />
          Leaderboard
        </h2>
        <span className={styles.count}>
          {entries.length} {entries.length === 1 ? "fan" : "fans"}
        </span>
      </header>

      {loading ? (
        <div className={styles.state}>Loading standings…</div>
      ) : entries.length === 0 ? (
        <div className={styles.state}>
          No scored predictions yet. Predict the next over to claim #1!
        </div>
      ) : (
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">#</th>
                <th scope="col">Fan</th>
                <th scope="col" className={styles.num}>
                  Pts
                </th>
                <th scope="col" className={styles.num}>
                  Exact
                </th>
                <th scope="col" className={styles.num}>
                  Acc%
                </th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => {
                const isMe = currentUserId && entry.user_id === currentUserId;
                return (
                  <tr key={entry.user_id} className={`${styles.row} ${isMe ? styles.meRow : ""}`}>
                    <td>
                      <span
                        className={`${styles.rank} ${
                          entry.rank === 1
                            ? styles.rankGold
                            : entry.rank === 2
                              ? styles.rankSilver
                              : entry.rank === 3
                                ? styles.rankBronze
                                : ""
                        }`}
                      >
                        {entry.rank}
                      </span>
                    </td>
                    <td className={styles.name}>
                      {entry.username}
                      {isMe && <span className={styles.youTag}>You</span>}
                    </td>
                    <td className={`${styles.num} ${styles.pts}`}>{entry.total_points}</td>
                    <td className={styles.num}>
                      {entry.correct_predictions}/{entry.total_predictions}
                    </td>
                    <td className={styles.num}>{entry.accuracy_pct.toFixed(0)}%</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
