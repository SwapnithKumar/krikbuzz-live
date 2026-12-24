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

  const inn1 = scorecard?.innings.find((i) => i.innings_number === 1);
  const inn2 = scorecard?.innings.find((i) => i.innings_number === 2);
  const m1 = inn1 ? getTeamMeta(inn1.batting_team) : null;
  const m2 = inn2 ? getTeamMeta(inn2.batting_team) : null;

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
          <span className={styles.metaVal}>
            {match.format ?? "T20"} ({match.overs_per_innings} overs per innings)
          </span>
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

      {inn1 && (
        <div className={styles.compareBlock}>
          <h3 className={styles.subTitle}>Innings Comparison</h3>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Metric</th>
                <th className={styles.num}>
                  {m1 ? `${m1.code} (1st)` : "1st Inn"}
                </th>
                <th className={styles.num}>
                  {m2 ? `${m2.code} (2nd)` : "2nd Inn"}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Total</td>
                <td className={`${styles.num} ${styles.bold}`}>
                  {inn1.total_runs}/{inn1.wickets} ({inn1.overs})
                </td>
                <td className={`${styles.num} ${styles.bold}`}>
                  {inn2 ? `${inn2.total_runs}/${inn2.wickets} (${inn2.overs})` : "—"}
                </td>
              </tr>
              <tr>
                <td>Run Rate</td>
                <td className={styles.num}>{inn1.run_rate.toFixed(2)}</td>
                <td className={styles.num}>{inn2 ? inn2.run_rate.toFixed(2) : "—"}</td>
              </tr>
              <tr>
                <td>Powerplay (1–6)</td>
                <td className={styles.num}>
                  {inn1.powerplay ? `${inn1.powerplay.runs}/${inn1.powerplay.wickets}` : "—"}
                </td>
                <td className={styles.num}>
                  {inn2?.powerplay ? `${inn2.powerplay.runs}/${inn2.powerplay.wickets}` : "—"}
                </td>
              </tr>
              <tr>
                <td>Fours</td>
                <td className={styles.num}>{inn1.fours}</td>
                <td className={styles.num}>{inn2 ? inn2.fours : "—"}</td>
              </tr>
              <tr>
                <td>Sixes</td>
                <td className={styles.num}>{inn1.sixes}</td>
                <td className={styles.num}>{inn2 ? inn2.sixes : "—"}</td>
              </tr>
              <tr>
                <td>Dot Balls</td>
                <td className={styles.num}>{inn1.dot_balls ?? 0}</td>
                <td className={styles.num}>{inn2 ? (inn2.dot_balls ?? 0) : "—"}</td>
              </tr>
              <tr>
                <td>Extras</td>
                <td className={styles.num}>{inn1.extras.total}</td>
                <td className={styles.num}>{inn2 ? inn2.extras.total : "—"}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
