import { useState } from "react";
import { usePreferences } from "../../features/prefs/PreferencesContext";
import { getTeamMeta } from "../../utils/teamColors";
import type { InningsScorecard, ScorecardData } from "../../types";
import styles from "./Scorecard.module.css";

export interface ScorecardProps {
  scorecard: ScorecardData | null;
  loading?: boolean;
}

function InningsBlock({ inn, t }: { inn: InningsScorecard; t: ReturnType<typeof usePreferences>["t"] }) {
  const batMeta = getTeamMeta(inn.batting_team);
  const label =
    inn.innings_type === "super_over"
      ? `Super Over (${inn.innings_number})`
      : inn.innings_number === 1
        ? "1st Innings"
        : inn.innings_number === 2
          ? "2nd Innings"
          : inn.innings_number === 3
            ? "3rd Innings"
            : `${inn.innings_number}th Innings`;
  const statusLabel = inn.is_declared
    ? "Declared"
    : inn.is_forfeited
      ? "Forfeited"
      : inn.status === "completed"
        ? "Completed"
        : "In Progress";

  return (
    <article className={styles.inningsBlock}>
      <header className={styles.inningsHeader} style={{ borderLeftColor: batMeta.color }}>
        <div>
          <span className={styles.innEyebrow}>
            {label} · {statusLabel}
            {inn.is_follow_on ? " · Follow-on" : ""}
          </span>
          <h3 className={styles.innTitle}>
            {inn.batting_team} <span className={styles.vsBowl}>vs {inn.bowling_team}</span>
          </h3>
        </div>
        <div className={styles.innTotal}>
          <strong>
            {inn.total_runs}/{inn.wickets}
            {inn.is_declared ? "d" : inn.is_forfeited ? "f" : ""}
          </strong>{" "}
          <span>
            ({inn.overs} ov · RR {inn.run_rate.toFixed(2)})
          </span>
        </div>
      </header>

      {inn.batting.length === 0 ? (
        <div className={styles.emptySmall}>Yet to bat.</div>
      ) : (
        <>
          <div className={styles.sectionHeader}>
            <span>{t.batting} — {inn.batting_team}</span>
            {inn.powerplay && (
              <span className={styles.sectionScore}>
                Powerplay: {inn.powerplay.runs}/{inn.powerplay.wickets} ({inn.powerplay.overs})
              </span>
            )}
          </div>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Batter</th>
                  <th className={styles.num}>R</th>
                  <th className={styles.num}>B</th>
                  <th className={styles.num}>4s</th>
                  <th className={styles.num}>6s</th>
                  <th className={styles.num}>SR</th>
                </tr>
              </thead>
              <tbody>
                {inn.batting.map((b) => (
                  <tr key={b.name} className={!b.dismissed ? styles.activeRow : ""}>
                    <td>
                      <span className={styles.playerName}>
                        {b.name}
                        {!b.dismissed && <span className={styles.notOut}>*</span>}
                      </span>
                      <span className={styles.dismissal}>
                        {b.dismissed
                          ? b.dismissal_text ?? (b.wicket_type ?? "out").replace("_", " ")
                          : b.wicket_type === "retired_hurt"
                            ? "retired hurt"
                            : "not out"}
                      </span>
                    </td>
                    <td className={`${styles.num} ${styles.bold}`}>{b.runs}</td>
                    <td className={styles.num}>{b.balls}</td>
                    <td className={styles.num}>{b.fours}</td>
                    <td className={styles.num}>{b.sixes}</td>
                    <td className={styles.num}>{b.strike_rate.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className={styles.extrasLine}>
            <strong>{t.extras}:</strong> {inn.extras.total} (wd {inn.extras.wide}, nb{" "}
            {inn.extras.no_ball}, b {inn.extras.bye}, lb {inn.extras.leg_bye})
          </p>

          {inn.did_not_bat && inn.did_not_bat.length > 0 && (
            <p className={styles.dnbLine}>
              <strong>Did not bat:</strong> {inn.did_not_bat.join(", ")}
            </p>
          )}

          <div className={styles.sectionHeader}>
            <span>{t.bowlingTable} — {inn.bowling_team}</span>
          </div>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Bowler</th>
                  <th className={styles.num}>O</th>
                  <th className={styles.num}>M</th>
                  <th className={styles.num}>R</th>
                  <th className={styles.num}>W</th>
                  <th className={styles.num}>Econ</th>
                </tr>
              </thead>
              <tbody>
                {inn.bowling.map((bw) => (
                  <tr key={bw.name}>
                    <td className={styles.playerName}>{bw.name}</td>
                    <td className={styles.num}>{bw.overs}</td>
                    <td className={styles.num}>{bw.maidens ?? 0}</td>
                    <td className={styles.num}>{bw.runs_conceded}</td>
                    <td className={`${styles.num} ${styles.boldWkt}`}>{bw.wickets}</td>
                    <td className={styles.num}>{bw.economy.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {inn.fall_of_wickets.length > 0 && (
            <>
              <div className={styles.sectionHeader}>{t.fallOfWickets}</div>
              <p className={styles.fowText}>
                {inn.fall_of_wickets.map((fw, idx) => (
                  <span key={fw.wicket_number}>
                    {idx > 0 && ", "}
                    <strong>
                      {fw.score}-{fw.wicket_number}
                    </strong>{" "}
                    <em>
                      ({fw.batter}, {fw.overs})
                    </em>
                  </span>
                ))}
              </p>
            </>
          )}
        </>
      )}
    </article>
  );
}

export function Scorecard({ scorecard, loading = false }: ScorecardProps) {
  const { t } = usePreferences();
  const [view, setView] = useState<"all" | number>("all");

  if (loading) return <div className={styles.empty}>Loading scorecard…</div>;

  const inningsList = scorecard?.innings ?? [];
  if (
    inningsList.length === 0 ||
    inningsList.every((i) => i.batting.length === 0 && i.bowling.length === 0)
  ) {
    return <div className={styles.empty}>{t.noScorecard}</div>;
  }

  const visible =
    view === "all" ? inningsList : inningsList.filter((i) => i.innings_number === view);

  return (
    <section className={styles.wrap} aria-label="Full match scorecard">
      <div className={styles.innTabs} role="tablist" aria-label="Select innings">
        <button
          type="button"
          role="tab"
          aria-selected={view === "all"}
          className={`${styles.innTab} ${view === "all" ? styles.innTabActive : ""}`}
          onClick={() => setView("all")}
        >
          All Innings
        </button>
        {inningsList.map((inn) => (
          <button
            key={inn.innings_number}
            type="button"
            role="tab"
            aria-selected={view === inn.innings_number}
            className={`${styles.innTab} ${view === inn.innings_number ? styles.innTabActive : ""}`}
            onClick={() => setView(inn.innings_number)}
          >
            Inn {inn.innings_number}: {getTeamMeta(inn.batting_team).code}{" "}
            {inn.total_runs}/{inn.wickets}
            {inn.is_declared ? "d" : ""} ({inn.overs})
          </button>
        ))}
      </div>

      {visible.map((inn) => (
        <InningsBlock key={inn.innings_number} inn={inn} t={t} />
      ))}
    </section>
  );
}
