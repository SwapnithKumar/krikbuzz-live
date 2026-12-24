import { useState } from "react";
import { getTeamMeta } from "../../utils/teamColors";
import type { ScorecardData } from "../../types";
import styles from "./MatchCharts.module.css";

export interface MatchChartsProps {
  scorecard: ScorecardData | null;
  oversPerInnings?: number;
}

export function MatchCharts({ scorecard, oversPerInnings = 20 }: MatchChartsProps) {
  const [chartType, setChartType] = useState<"manhattan" | "worm">("manhattan");
  const [hoveredOver, setHoveredOver] = useState<number | null>(null);

  const inningsList = scorecard?.innings ?? [];
  const hasOvers = inningsList.some((inn) => (inn.overs_series?.length ?? 0) > 0);
  if (!hasOvers) {
    return <div className={styles.empty}>Match graphs appear once the first over starts.</div>;
  }

  const activeInn = inningsList[inningsList.length - 1];
  const inn1 = inningsList.find((i) => i.innings_number === 1);
  const inn2 = inningsList.find((i) => i.innings_number === 2);

  const m1 = inn1 ? getTeamMeta(inn1.batting_team) : null;
  const m2 = inn2 ? getTeamMeta(inn2.batting_team) : null;

  // Manhattan geometry
  const maxOverRuns = Math.max(
    12,
    ...inningsList.flatMap((i) => (i.overs_series ?? []).map((o) => o.runs)),
  );
  const totalOversX = Math.max(
    oversPerInnings,
    ...inningsList.map((i) => Math.max(0, ...(i.overs_series ?? []).map((o) => o.over))),
  );

  // Worm geometry
  const maxCumRuns = Math.max(
    40,
    ...inningsList.flatMap((i) => (i.overs_series ?? []).map((o) => o.cumulative_runs)),
    activeInn.target ?? 0,
  );
  const svgW = 640;
  const svgH = 220;
  const padL = 36;
  const padR = 16;
  const padT = 18;
  const padB = 28;
  const plotW = svgW - padL - padR;
  const plotH = svgH - padT - padB;

  const toWormPath = (series: { over: number; cumulative_runs: number }[]) => {
    if (series.length === 0) return "";
    const pts = [{ over: 0, cumulative_runs: 0 }, ...series];
    return pts
      .map((p, idx) => {
        const x = padL + (p.over / totalOversX) * plotW;
        const y = padT + plotH - (p.cumulative_runs / maxCumRuns) * plotH;
        return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  };

  // Active innings scoring breakdown
  const dotCount = activeInn.dot_balls ?? 0;
  const foursRuns = activeInn.fours * 4;
  const sixesRuns = activeInn.sixes * 6;
  const extrasRuns = activeInn.extras.total;
  const runningRuns = Math.max(0, activeInn.total_runs - foursRuns - sixesRuns - extrasRuns);
  const denom = Math.max(1, activeInn.total_runs);

  const hoverData =
    hoveredOver !== null
      ? activeInn.overs_series?.find((o) => o.over === hoveredOver) ?? null
      : null;

  return (
    <section className={styles.wrap} aria-label="Match analytics charts">
      <div className={styles.toolbar}>
        <div className={styles.toggle}>
          <button
            type="button"
            className={`${styles.toggleBtn} ${chartType === "manhattan" ? styles.toggleActive : ""}`}
            onClick={() => setChartType("manhattan")}
          >
            Manhattan (Runs / Over)
          </button>
          <button
            type="button"
            className={`${styles.toggleBtn} ${chartType === "worm" ? styles.toggleActive : ""}`}
            onClick={() => setChartType("worm")}
          >
            Worm (Cumulative)
          </button>
        </div>

        <div className={styles.legend}>
          {inn1 && m1 && (
            <span className={styles.legendItem}>
              <span className={styles.swatch} style={{ backgroundColor: m1.color }} />
              {m1.code}
            </span>
          )}
          {inn2 && m2 && (
            <span className={styles.legendItem}>
              <span className={styles.swatch} style={{ backgroundColor: m2.color }} />
              {m2.code}
            </span>
          )}
          <span className={styles.legendItem}>
            <span className={styles.wicketDot} /> Wkt
          </span>
        </div>
      </div>

      {chartType === "manhattan" ? (
        <div className={styles.chartBox}>
          <svg
            viewBox={`0 0 ${svgW} ${svgH}`}
            className={styles.svg}
            role="img"
            aria-label="Manhattan runs per over chart"
          >
            {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
              const y = padT + plotH * (1 - frac);
              return (
                <g key={frac}>
                  <line x1={padL} y1={y} x2={svgW - padR} y2={y} className={styles.gridLine} />
                  <text x={padL - 8} y={y + 3} className={styles.axisText} textAnchor="end">
                    {Math.round(maxOverRuns * frac)}
                  </text>
                </g>
              );
            })}

            {Array.from({ length: totalOversX }, (_, idx) => {
              const ov = idx + 1;
              const o1 = inn1?.overs_series?.find((o) => o.over === ov);
              const o2 = inn2?.overs_series?.find((o) => o.over === ov);
              const groupW = plotW / totalOversX;
              const barW = o2 ? Math.max(4, groupW * 0.36) : Math.max(6, groupW * 0.58);
              const gx = padL + idx * groupW + groupW * 0.14;

              return (
                <g
                  key={ov}
                  onMouseEnter={() => setHoveredOver(ov)}
                  onMouseLeave={() => setHoveredOver(null)}
                >
                  {o1 && m1 && (
                    <>
                      <rect
                        x={gx}
                        y={padT + plotH - (o1.runs / maxOverRuns) * plotH}
                        width={barW}
                        height={Math.max(2, (o1.runs / maxOverRuns) * plotH)}
                        rx={2}
                        fill={m1.color}
                        opacity={inn2 ? 0.55 : 0.92}
                      />
                      {o1.wickets > 0 && (
                        <circle
                          cx={gx + barW / 2}
                          cy={padT + plotH - (o1.runs / maxOverRuns) * plotH - 6}
                          r={3.5}
                          fill="var(--accent-wicket)"
                        />
                      )}
                    </>
                  )}
                  {o2 && m2 && (
                    <>
                      <rect
                        x={gx + barW + 2}
                        y={padT + plotH - (o2.runs / maxOverRuns) * plotH}
                        width={barW}
                        height={Math.max(2, (o2.runs / maxOverRuns) * plotH)}
                        rx={2}
                        fill={m2.color}
                      />
                      {o2.wickets > 0 && (
                        <circle
                          cx={gx + barW + 2 + barW / 2}
                          cy={padT + plotH - (o2.runs / maxOverRuns) * plotH - 6}
                          r={3.5}
                          fill="var(--accent-wicket)"
                        />
                      )}
                    </>
                  )}
                  {(ov === 1 || ov % 5 === 0 || ov === totalOversX) && (
                    <text
                      x={padL + (idx + 0.5) * groupW}
                      y={svgH - 8}
                      className={styles.axisText}
                      textAnchor="middle"
                    >
                      {ov}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
          {hoverData && (
            <p className={styles.tooltip}>
              Over {hoverData.over}: <strong>{hoverData.runs} runs</strong>
              {hoverData.wickets > 0 ? `, ${hoverData.wickets} wkt` : ""} · {hoverData.bowler} (
              {hoverData.balls.join(" ")})
            </p>
          )}
        </div>
      ) : (
        <div className={styles.chartBox}>
          <svg
            viewBox={`0 0 ${svgW} ${svgH}`}
            className={styles.svg}
            role="img"
            aria-label="Worm cumulative runs graph"
          >
            {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
              const y = padT + plotH * (1 - frac);
              return (
                <g key={frac}>
                  <line x1={padL} y1={y} x2={svgW - padR} y2={y} className={styles.gridLine} />
                  <text x={padL - 8} y={y + 3} className={styles.axisText} textAnchor="end">
                    {Math.round(maxCumRuns * frac)}
                  </text>
                </g>
              );
            })}
            {activeInn.target && activeInn.target > 0 && (() => {
              const ty = padT + plotH - (activeInn.target / maxCumRuns) * plotH;
              return (
                <g>
                  <line
                    x1={padL}
                    y1={ty}
                    x2={svgW - padR}
                    y2={ty}
                    className={styles.targetLine}
                  />
                  <text x={svgW - padR} y={Math.max(11, ty - 4)} className={styles.targetText} textAnchor="end">
                    Target {activeInn.target}
                  </text>
                </g>
              );
            })()}
            {inn1 && m1 && (
              <>
                <path
                  d={toWormPath(inn1.overs_series ?? [])}
                  fill="none"
                  stroke={m1.color}
                  strokeWidth={2.5}
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
                {(inn1.overs_series ?? [])
                  .filter((o) => o.wickets > 0)
                  .map((o) => (
                    <circle
                      key={`w1-${o.over}`}
                      cx={padL + (o.over / totalOversX) * plotW}
                      cy={padT + plotH - (o.cumulative_runs / maxCumRuns) * plotH}
                      r={4}
                      fill="var(--accent-wicket)"
                      stroke="var(--bg-surface)"
                      strokeWidth={1.5}
                    />
                  ))}
              </>
            )}
            {inn2 && m2 && (
              <>
                <path
                  d={toWormPath(inn2.overs_series ?? [])}
                  fill="none"
                  stroke={m2.color}
                  strokeWidth={2.5}
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
                {(inn2.overs_series ?? [])
                  .filter((o) => o.wickets > 0)
                  .map((o) => (
                    <circle
                      key={`w2-${o.over}`}
                      cx={padL + (o.over / totalOversX) * plotW}
                      cy={padT + plotH - (o.cumulative_runs / maxCumRuns) * plotH}
                      r={4}
                      fill="var(--accent-wicket)"
                      stroke="var(--bg-surface)"
                      strokeWidth={1.5}
                    />
                  ))}
              </>
            )}
            {[0, 5, 10, 15, totalOversX].map((ov) => (
              <text
                key={ov}
                x={padL + (ov / totalOversX) * plotW}
                y={svgH - 8}
                className={styles.axisText}
                textAnchor="middle"
              >
                {ov}
              </text>
            ))}
          </svg>
        </div>
      )}

      {/* Scoring Composition Breakdown */}
      <div className={styles.breakdown}>
        <div className={styles.breakHeader}>
          <span>{activeInn.batting_team} Run Sources</span>
          <span className={styles.breakMeta}>{dotCount} dot balls</span>
        </div>
        <div className={styles.breakBar} aria-hidden="true">
          <div style={{ width: `${(sixesRuns / denom) * 100}%`, backgroundColor: "var(--accent-six)" }} />
          <div style={{ width: `${(foursRuns / denom) * 100}%`, backgroundColor: "var(--accent-four)" }} />
          <div style={{ width: `${(runningRuns / denom) * 100}%`, backgroundColor: "var(--accent-runs)" }} />
          <div style={{ width: `${(extrasRuns / denom) * 100}%`, backgroundColor: "var(--accent-extra)" }} />
        </div>
        <div className={styles.breakStats}>
          <span>
            <i className={styles.dotSw} style={{ backgroundColor: "var(--accent-six)" }} />
            6s: <strong>{activeInn.sixes}</strong> ({sixesRuns})
          </span>
          <span>
            <i className={styles.dotSw} style={{ backgroundColor: "var(--accent-four)" }} />
            4s: <strong>{activeInn.fours}</strong> ({foursRuns})
          </span>
          <span>
            <i className={styles.dotSw} style={{ backgroundColor: "var(--accent-runs)" }} />
            Running: <strong>{runningRuns}</strong>
          </span>
          <span>
            <i className={styles.dotSw} style={{ backgroundColor: "var(--accent-extra)" }} />
            Extras: <strong>{extrasRuns}</strong>
          </span>
        </div>
      </div>
    </section>
  );
}
