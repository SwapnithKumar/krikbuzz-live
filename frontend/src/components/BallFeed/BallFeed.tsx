import { Fragment, useState } from "react";
import { usePreferences } from "../../features/prefs/PreferencesContext";
import { getBallOutcome } from "../../utils/cricket";
import type { BallEvent, InningsSummaryEvent } from "../../types";
import styles from "./BallFeed.module.css";

export interface BallFeedProps {
  balls: BallEvent[];
  commentaryBySeq: Record<number, { text: string; provider: string }>;
  inningsSummary: InningsSummaryEvent | null;
  ballsPerOver?: number;
}

type EventFilter = "all" | "wickets" | "boundaries" | "sixes" | "fours";

function formatInstantCommentary(ball: BallEvent): string {
  const overBall = `${ball.over - 1}.${ball.ball}`;
  const score = `${ball.score.runs}/${ball.score.wickets}`;
  if (ball.wicket) {
    const victim = ball.dismissed_batter ?? ball.striker;
    const how = (ball.wicket_type ?? "out").replace("_", " ");
    return `${overBall} OUT! ${ball.bowler} removes ${victim} (${how}). ${score}.`;
  }
  if (ball.extra_type === "wide") {
    return `${overBall} Wide from ${ball.bowler}, ${ball.extras} extra run${ball.extras === 1 ? "" : "s"} added. ${score}.`;
  }
  if (ball.extra_type === "no_ball") {
    return `${overBall} No-ball by ${ball.bowler}! ${ball.total_runs} total run(s) added. ${score}.`;
  }
  if (ball.extra_type === "bye" || ball.extra_type === "leg_bye") {
    return `${overBall} ${ball.extras} ${ball.extra_type.replace("_", "-")} taken off ${ball.bowler}. ${score}.`;
  }
  if (ball.batter_runs === 6) {
    return `${overBall} SIX! ${ball.striker} launches ${ball.bowler} over the rope! ${score}.`;
  }
  if (ball.batter_runs === 4) {
    return `${overBall} FOUR! ${ball.striker} finds the boundary off ${ball.bowler}. ${score}.`;
  }
  if (ball.batter_runs === 0) {
    return `${overBall} Dot ball — tight line from ${ball.bowler} to ${ball.striker}. ${score}.`;
  }
  return `${overBall} ${ball.batter_runs} run${ball.batter_runs === 1 ? "" : "s"} — ${ball.striker} off ${ball.bowler}. ${score}.`;
}

export function BallFeed({
  balls,
  commentaryBySeq,
  inningsSummary,
  ballsPerOver = 6,
}: BallFeedProps) {
  const { t } = usePreferences();
  const [innFilter, setInnFilter] = useState<"all" | number>("all");
  const [eventFilter, setEventFilter] = useState<EventFilter>("all");

  const presentInnings = Array.from(new Set(balls.map((b) => b.innings))).sort((a, b) => a - b);
  const hasMultipleInnings = presentInnings.length > 1;

  const byInnings = innFilter === "all" ? balls : balls.filter((b) => b.innings === innFilter);
  const filteredBalls = byInnings.filter((b) => {
    if (eventFilter === "wickets") return b.wicket;
    if (eventFilter === "boundaries") return b.batter_runs === 4 || b.batter_runs === 6;
    if (eventFilter === "sixes") return b.batter_runs === 6;
    if (eventFilter === "fours") return b.batter_runs === 4;
    return true;
  });

  const ordered = [...filteredBalls].sort((a, b) => b.seq - a.seq);

  const overTotals = new Map<string, number>();
  for (const b of balls) {
    const key = `${b.cycle}-${b.innings}-${b.over}`;
    overTotals.set(key, (overTotals.get(key) ?? 0) + b.total_runs);
  }

  const counts = {
    wickets: byInnings.filter((b) => b.wicket).length,
    boundaries: byInnings.filter((b) => b.batter_runs === 4 || b.batter_runs === 6).length,
    sixes: byInnings.filter((b) => b.batter_runs === 6).length,
    fours: byInnings.filter((b) => b.batter_runs === 4).length,
  };

  return (
    <section className={styles.wrap} aria-label="Ball-by-ball commentary">
      {inningsSummary && (
        <details className={styles.summaryCard} aria-label="Innings summary">
          <summary className={styles.summaryEyebrow}>
            Innings {inningsSummary.innings} highlights
          </summary>
          <p className={styles.summaryHeadline}>{inningsSummary.headline}</p>
          {(inningsSummary.top_scorer_name || inningsSummary.top_bowler_name) && (
            <div className={styles.summaryLeaders}>
              {inningsSummary.top_scorer_name && (
                <span>
                  Top Batter: <strong>{inningsSummary.top_scorer_name}</strong>{" "}
                  {inningsSummary.top_scorer_runs ?? 0}({inningsSummary.top_scorer_balls ?? 0})
                </span>
              )}
              {inningsSummary.top_bowler_name && (
                <span>
                  Top Bowler: <strong>{inningsSummary.top_bowler_name}</strong>{" "}
                  {inningsSummary.top_bowler_wickets ?? 0}-{inningsSummary.top_bowler_runs ?? 0}
                </span>
              )}
            </div>
          )}
          <ul className={styles.summaryList}>
            {inningsSummary.highlights.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </details>
      )}

      <div className={styles.feedTitle}>
        <h2>Ball by ball</h2>
        <span>Latest first</span>
      </div>
      {balls.length > 0 && (
        <div className={styles.filterToolbar}>
          {hasMultipleInnings && (
            <div className={styles.innFilterBar} role="tablist" aria-label="Filter by innings">
              {(
                [
                  ["all", "All"],
                  ...presentInnings.map(
                    (num) =>
                      [
                        num,
                        num === 1
                          ? "1st Inn"
                          : num === 2
                            ? "2nd Inn"
                            : num === 3
                              ? "3rd Inn"
                              : `${num}th Inn`,
                      ] as const,
                  ),
                ] as const
              ).map(([val, label]) => (
                <button
                  key={String(val)}
                  type="button"
                  role="tab"
                  aria-selected={innFilter === val}
                  className={`${styles.innFilterBtn} ${
                    innFilter === val ? styles.innFilterActive : ""
                  }`}
                  onClick={() => setInnFilter(val)}
                >
                  {label}
                </button>
              ))}
            </div>
          )}

          <div className={styles.eventFilters} role="group" aria-label="Filter key moments">
            {(
              [
                ["all", "All Balls"],
                ["wickets", `W (${counts.wickets})`],
                ["boundaries", `4s & 6s (${counts.boundaries})`],
                ["sixes", `6s (${counts.sixes})`],
                ["fours", `4s (${counts.fours})`],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={`${styles.evtChip} ${eventFilter === key ? styles.evtChipActive : ""} ${
                  key === "wickets" && eventFilter === key ? styles.evtWkt : ""
                }`}
                aria-pressed={eventFilter === key}
                onClick={() => setEventFilter(key)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      )}

      {ordered.length === 0 ? (
        <div className={styles.empty}>
          {balls.length === 0 ? t.noDeliveries : "No deliveries match the selected moment filter."}
        </div>
      ) : (
        <ul className={styles.list} aria-live="polite">
          {ordered.slice(0, 45).map((ball) => {
            const outcome = getBallOutcome(ball);
            const comm =
              commentaryBySeq[ball.seq] ??
              (ball.commentary
                ? { text: ball.commentary, provider: ball.commentary_provider ?? "deterministic" }
                : { text: formatInstantCommentary(ball), provider: "instant" });
            const isOverEnd =
              eventFilter === "all" && ball.is_legal && ball.ball === ballsPerOver;
            const overKey = `${ball.cycle}-${ball.innings}-${ball.over}`;

            return (
              <Fragment key={ball.id}>
                {isOverEnd && (
                  <li className={styles.overBand} role="separator">
                    <span>END OF OVER {ball.over}</span>
                    <span className={styles.overBandMeta}>
                      {overTotals.get(overKey) ?? 0} {t.runs} · {ball.score.runs}/
                      {ball.score.wickets}
                    </span>
                  </li>
                )}
                <li
                  className={`${styles.row} ${
                    outcome.tone === "wicket"
                      ? styles.rowWicket
                      : outcome.tone === "six"
                        ? styles.rowSix
                        : outcome.tone === "four"
                          ? styles.rowFour
                          : ""
                  }`}
                >
                  <div className={styles.leftCol}>
                    <span className={styles.overNum}>
                      {ball.over - 1}.{ball.ball}
                    </span>
                    <span className={`${styles.circle} ${styles[outcome.tone]}`}>
                      {outcome.label}
                    </span>
                  </div>

                  <div className={styles.body}>
                    <div className={styles.matchup}>
                      <span className={styles.matchupText}>
                        <strong>{ball.bowler}</strong> to <strong>{ball.striker}</strong>
                      </span>
                      <span className={styles.runningScore}>
                        {ball.score.runs}/{ball.score.wickets}
                      </span>
                    </div>
                    {comm ? (
                      <p className={styles.commentary}>
                        {outcome.tone === "wicket" && (
                          <span className={`${styles.momentTag} ${styles.momentWicket}`}>
                            WICKET
                          </span>
                        )}
                        {outcome.tone === "six" && (
                          <span className={`${styles.momentTag} ${styles.momentSix}`}>SIX</span>
                        )}
                        {outcome.tone === "four" && (
                          <span className={`${styles.momentTag} ${styles.momentFour}`}>FOUR</span>
                        )}
                        {comm.text.replace(/^\d+\.\d+\s+/, "")}
                      </p>
                    ) : (
                      <p className={styles.commentaryPending}>Commentary incoming…</p>
                    )}
                  </div>
                </li>
              </Fragment>
            );
          })}
        </ul>
      )}
    </section>
  );
}
