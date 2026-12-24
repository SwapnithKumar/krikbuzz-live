import { Calendar, MapPin, Trophy } from "lucide-react";
import { getTeamMeta } from "../../utils/teamColors";
import type { MatchInfo, ScorecardData } from "../../types";
import styles from "./MatchInfoTab.module.css";

export interface MatchInfoTabProps {
  match: MatchInfo | null;
  scorecard: ScorecardData | null;
}

export function MatchInfoTab({ match, scorecard }: MatchInfoTabProps) {
  if (!match) {
    return <div className={styles.empty}>Loading match details…</div>;
  }

  const inningsList = scorecard?.innings ?? [];
  const formatLabel =
    match.format === "TEST" || match.format === "FIRST_CLASS"
      ? `${match.format} (Multi-day, ${match.max_days ?? 5} days)`
      : match.format === "HUNDRED"
        ? "The Hundred (100 balls per innings)"
        : `${match.format ?? "T20"} (${match.overs_per_innings} overs per innings)`;

  return (
    <section className={styles.wrap} aria-label="Match information and comparison">
      <div className={styles.metaList}>
        <div className={styles.metaRow}>
          <span className={styles.metaKey}>Series</span>
          <span className={styles.metaVal}>{match.series_name ?? "—"}</span>
        </div>
        <div className={styles.metaRow}>
          <span className={styles.metaKey}>Match</span>
          <span className={styles.metaVal}>{match.name}</span>
        </div>
        <div className={styles.metaRow}>
          <span className={styles.metaKey}>Format</span>
          <span className={styles.metaVal}>{formatLabel}</span>
        </div>
        <div className={styles.metaRow}>
          <span className={styles.metaKey}>
            <MapPin size={12} aria-hidden="true" /> Venue
          </span>
          <span className={styles.metaVal}>{match.venue ?? "—"}</span>
        </div>
        <div className={styles.metaRow}>
          <span className={styles.metaKey}>
            <Calendar size={12} aria-hidden="true" /> Toss
          </span>
          <span className={styles.metaVal}>
            {match.toss_winner
              ? `${match.toss_winner} elected to ${match.toss_decision ?? "bat"}`
              : "Pending"}
          </span>
        </div>
        {match.player_of_match_name && (
          <div className={styles.metaRow}>
            <span className={styles.metaKey}>
              <Trophy size={12} aria-hidden="true" /> Last POTM
            </span>
            <span className={styles.metaVal}>
              <strong>{match.player_of_match_name}</strong>
              {match.result_text ? ` (${match.result_text})` : ""}
            </span>
          </div>
        )}
      </div>

      {inningsList.length > 0 && (
        <div className={styles.compareBlock}>
          <h3 className={styles.subTitle}>Innings Comparison</h3>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Metric</th>
                {inningsList.map((inn) => {
                  const meta = getTeamMeta(inn.batting_team);
                  const ord =
                    inn.innings_number === 1
                      ? "1st"
                      : inn.innings_number === 2
                        ? "2nd"
                        : inn.innings_number === 3
                          ? "3rd"
                          : `${inn.innings_number}th`;
                  return (
                    <th key={inn.innings_number} className={styles.num}>
                      {meta.code} ({ord})
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Total</td>
                {inningsList.map((inn) => (
                  <td key={inn.innings_number} className={`${styles.num} ${styles.bold}`}>
                    {inn.total_runs}/{inn.wickets} ({inn.overs})
                  </td>
                ))}
              </tr>
              <tr>
                <td>Run Rate</td>
                {inningsList.map((inn) => (
                  <td key={inn.innings_number} className={styles.num}>
                    {inn.run_rate.toFixed(2)}
                  </td>
                ))}
              </tr>
              <tr>
                <td>Powerplay</td>
                {inningsList.map((inn) => (
                  <td key={inn.innings_number} className={styles.num}>
                    {inn.powerplay ? `${inn.powerplay.runs}/${inn.powerplay.wickets}` : "—"}
                  </td>
                ))}
              </tr>
              <tr>
                <td>Fours</td>
                {inningsList.map((inn) => (
                  <td key={inn.innings_number} className={styles.num}>
                    {inn.fours}
                  </td>
                ))}
              </tr>
              <tr>
                <td>Sixes</td>
                {inningsList.map((inn) => (
                  <td key={inn.innings_number} className={styles.num}>
                    {inn.sixes}
                  </td>
                ))}
              </tr>
              <tr>
                <td>Dot Balls</td>
                {inningsList.map((inn) => (
                  <td key={inn.innings_number} className={styles.num}>
                    {inn.dot_balls ?? 0}
                  </td>
                ))}
              </tr>
              <tr>
                <td>Extras</td>
                {inningsList.map((inn) => (
                  <td key={inn.innings_number} className={styles.num}>
                    {inn.extras.total}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
