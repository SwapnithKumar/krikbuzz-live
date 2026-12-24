import { useState } from "react";
import { AlertCircle, Flame, Target, TrendingUp } from "lucide-react";
import { Select } from "../shared";
import type { MatchAnalyticsData } from "../../types";
import styles from "./AnalyticsPanel.module.css";

export interface AnalyticsPanelProps {
  analytics: MatchAnalyticsData | null;
  loading?: boolean;
}

const SHOT_COLOR: Record<number, string> = {
  1: "#14b8a6",
  2: "#38bdf8",
  3: "#60a5fa",
  4: "#3b82f6",
  6: "#f59e0b",
};

const PITCH_LINES = ["wide_off", "off", "middle", "leg", "wide_leg"];
const PITCH_LENGTHS = ["yorker", "full", "good", "short"];

export function AnalyticsPanel({ analytics, loading = false }: AnalyticsPanelProps) {
  const [selectedInn, setSelectedInn] = useState<number | null>(null);
  const [batterFilter, setBatterFilter] = useState<string>("ALL");
  const [subView, setSubView] = useState<"wagon" | "pitch" | "phases" | "matchups">("wagon");

  if (loading) return <div className={styles.empty}>Loading deep match analytics…</div>;
  if (!analytics || analytics.innings.length === 0) {
    return (
      <div className={styles.empty}>Detailed analytics appear once deliveries are logged.</div>
    );
  }

  const activeInn =
    analytics.innings.find((i) => i.innings_number === selectedInn) ??
    analytics.innings[analytics.innings.length - 1];

  const batters = activeInn.batters.map((b) => b.name);
  const visibleShots =
    batterFilter === "ALL"
      ? activeInn.wagon_wheel
      : activeInn.wagon_wheel.filter((s) => s.batter === batterFilter);

  const visiblePitch =
    batterFilter === "ALL"
      ? activeInn.pitch_map
      : activeInn.pitch_map.filter((p) => p.batter === batterFilter);

  const zoneEntries = Object.entries(activeInn.wagon_zones).sort((a, b) => b[1] - a[1]);
  const maxZoneRuns = Math.max(1, ...zoneEntries.map(([, v]) => v));
  const maxPartner = Math.max(1, ...activeInn.partnerships.map((p) => p.runs));

  return (
    <section className={styles.wrap} aria-label="Advanced cricket analytics">
      {analytics.spatial_telemetry_mode === "simulated_estimate" && (
        <div className={styles.notice}>
          <AlertCircle size={13} aria-hidden="true" />
          <span>
            The wagon wheel and pitch map show <strong>simulated estimates</strong>.
          </span>
        </div>
      )}

      <div className={styles.topControls}>
        <div className={styles.innPills}>
          {analytics.innings.map((inn) => (
            <button
              key={inn.innings_number}
              type="button"
              className={`${styles.pill} ${
                activeInn.innings_number === inn.innings_number ? styles.pillActive : ""
              }`}
              onClick={() => {
                setSelectedInn(inn.innings_number);
                setBatterFilter("ALL");
              }}
            >
              Inn {inn.innings_number}: {inn.batting_team}
            </button>
          ))}
        </div>

        <Select
          ariaLabel="Filter by batter"
          value={batterFilter}
          onChange={setBatterFilter}
          align="right"
          options={[
            { value: "ALL", label: "All batters" },
            ...batters.map((name) => ({ value: name, label: name })),
          ]}
        />
      </div>

      <div className={styles.subTabs} role="tablist" aria-label="Analytics view">
        {(
          [
            ["wagon", "Wagon Wheel"],
            ["pitch", "Pitch Map"],
            ["phases", "Phases & Stands"],
            ["matchups", "Matchups"],
          ] as const
        ).map(([k, label]) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={subView === k}
            className={`${styles.subTab} ${subView === k ? styles.subTabActive : ""}`}
            onClick={() => setSubView(k)}
          >
            {label}
          </button>
        ))}
      </div>

      {subView === "wagon" && (
        <div className={styles.wagonGrid}>
          <div className={styles.svgCard}>
            <svg
              viewBox="0 0 260 260"
              className={styles.wagonSvg}
              role="img"
              aria-label="Wagon wheel shot chart"
            >
              <circle cx="130" cy="130" r="118" className={styles.fieldOuter} />
              <circle cx="130" cy="130" r="70" className={styles.fieldInner} />
              <rect x="124" y="114" width="12" height="32" rx="2" className={styles.pitchRect} />
              {[0, 45, 90, 135, 180, 225, 270, 315].map((deg) => {
                const rad = (deg * Math.PI) / 180;
                return (
                  <line
                    key={deg}
                    x1="130"
                    y1="130"
                    x2={130 + Math.cos(rad) * 118}
                    y2={130 + Math.sin(rad) * 118}
                    className={styles.sectorLine}
                  />
                );
              })}
              {visibleShots.map((s) => {
                const rad = ((s.angle - 90) * Math.PI) / 180;
                const r = s.distance * 114;
                const x2 = 130 + Math.cos(rad) * r;
                const y2 = 130 + Math.sin(rad) * r;
                const col = SHOT_COLOR[s.runs] ?? "#94a3b8";
                return (
                  <g key={s.seq}>
                    <line
                      x1="130"
                      y1="130"
                      x2={x2}
                      y2={y2}
                      stroke={col}
                      strokeWidth={s.runs >= 4 ? 2.2 : 1.4}
                      opacity={s.runs >= 4 ? 0.92 : 0.65}
                    >
                      <title>{`${s.over_ball} ${s.batter}: ${s.runs} run(s) (${s.zone})`}</title>
                    </line>
                    {s.runs >= 4 && <circle cx={x2} cy={y2} r={2.8} fill={col} />}
                  </g>
                );
              })}
              <circle cx="130" cy="130" r="3" fill="var(--text-primary)" />
            </svg>
            <div className={styles.legend}>
              <span>
                <i style={{ background: "#14b8a6" }} /> 1–3
              </span>
              <span>
                <i style={{ background: "#3b82f6" }} /> 4s
              </span>
              <span>
                <i style={{ background: "#f59e0b" }} /> 6s
              </span>
            </div>
          </div>

          <div className={styles.zoneList}>
            <h4 className={styles.blockTitle}>
              <Target size={14} aria-hidden="true" /> Scoring Zones
            </h4>
            {zoneEntries.map(([zone, runs]) => (
              <div key={zone} className={styles.zoneRow}>
                <span className={styles.zoneName}>{zone}</span>
                <div className={styles.zoneTrack}>
                  <div
                    className={styles.zoneFill}
                    style={{ width: `${(runs / maxZoneRuns) * 100}%` }}
                  />
                </div>
                <span className={styles.zoneVal}>{runs}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {subView === "pitch" && (
        <div className={styles.pitchCard}>
          <svg
            viewBox="0 0 320 230"
            className={styles.pitchSvg}
            role="img"
            aria-label="Pitch line and length map"
          >
            <rect x="40" y="18" width="240" height="190" rx="6" className={styles.pitchSurface} />
            {[1, 2, 3].map((i) => (
              <line
                key={`len-${i}`}
                x1="40"
                y1={18 + (190 / 4) * i}
                x2="280"
                y2={18 + (190 / 4) * i}
                className={styles.sectorLine}
              />
            ))}
            {[1, 2, 3, 4].map((i) => (
              <line
                key={`ln-${i}`}
                x1={40 + (240 / 5) * i}
                y1="18"
                x2={40 + (240 / 5) * i}
                y2="208"
                className={styles.sectorLine}
              />
            ))}
            {PITCH_LENGTHS.map((len, rIdx) => (
              <text
                key={len}
                x="34"
                y={18 + (190 / 4) * rIdx + 28}
                className={styles.axisText}
                textAnchor="end"
              >
                {len}
              </text>
            ))}
            {PITCH_LINES.map((ln, cIdx) => (
              <text
                key={ln}
                x={40 + (240 / 5) * cIdx + 24}
                y="222"
                className={styles.axisText}
                textAnchor="middle"
              >
                {ln.replace("_", " ")}
              </text>
            ))}
            {visiblePitch.map((pt) => {
              const li = Math.max(0, PITCH_LINES.indexOf(pt.line));
              const le = Math.max(0, PITCH_LENGTHS.indexOf(pt.length));
              const jitterX = ((pt.seq * 37) % 28) - 14;
              const jitterY = ((pt.seq * 53) % 24) - 12;
              const cx = 40 + (240 / 5) * li + 24 + jitterX;
              const cy = 18 + (190 / 4) * le + 24 + jitterY;
              const fill = pt.wicket
                ? "#ef4444"
                : pt.runs >= 6
                  ? "#f59e0b"
                  : pt.runs >= 4
                    ? "#3b82f6"
                    : pt.runs === 0
                      ? "#94a3b8"
                      : "#14b8a6";
              return (
                <circle
                  key={pt.seq}
                  cx={cx}
                  cy={cy}
                  r={pt.wicket ? 5.5 : 4}
                  fill={fill}
                  opacity={0.88}
                >
                  <title>{`${pt.over_ball} ${pt.bowler} → ${pt.batter}: ${pt.line}/${pt.length} (${pt.wicket ? "WICKET" : `${pt.runs}r`})`}</title>
                </circle>
              );
            })}
          </svg>
          <div className={styles.legend}>
            <span>
              <i style={{ background: "#94a3b8" }} /> Dot
            </span>
            <span>
              <i style={{ background: "#14b8a6" }} /> 1–3
            </span>
            <span>
              <i style={{ background: "#3b82f6" }} /> 4
            </span>
            <span>
              <i style={{ background: "#f59e0b" }} /> 6
            </span>
            <span>
              <i style={{ background: "#ef4444" }} /> Wicket
            </span>
          </div>
        </div>
      )}

      {subView === "phases" && (
        <div className={styles.stack}>
          <div>
            <h4 className={styles.blockTitle}>
              <TrendingUp size={14} aria-hidden="true" /> Phase-wise Performance
            </h4>
            <div className={styles.phaseGrid}>
              {activeInn.phases.map((ph) => (
                <div key={ph.phase} className={styles.phaseCard}>
                  <span className={styles.phaseLabel}>{ph.phase.replace("_", " ")}</span>
                  <strong className={styles.phaseScore}>
                    {ph.runs}/{ph.wickets}
                  </strong>
                  <span className={styles.phaseMeta}>
                    {ph.overs} ov · RR {ph.run_rate}
                  </span>
                  <span className={styles.phaseMeta}>
                    {ph.fours}×4 · {ph.sixes}×6 · {ph.dots} dots
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h4 className={styles.blockTitle}>Partnerships</h4>
            <div className={styles.partners}>
              {activeInn.partnerships.map((p) => (
                <div key={p.wicket} className={styles.partnerRow}>
                  <span className={styles.partnerWkt}>
                    {p.wicket}w{p.unbroken ? "*" : ""}
                  </span>
                  <div className={styles.partnerBarWrap}>
                    <div
                      className={styles.partnerBar}
                      style={{ width: `${Math.max(8, (p.runs / maxPartner) * 100)}%` }}
                    />
                  </div>
                  <span className={styles.partnerVal}>
                    <strong>{p.runs}</strong> ({p.balls}b)
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {subView === "matchups" && (
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Batter</th>
                <th>vs Bowler</th>
                <th className={styles.num}>R</th>
                <th className={styles.num}>B</th>
                <th className={styles.num}>Out</th>
                <th className={styles.num}>SR</th>
              </tr>
            </thead>
            <tbody>
              {activeInn.matchups.map((mu) => (
                <tr key={`${mu.batter}-${mu.bowler}`}>
                  <td>{mu.batter}</td>
                  <td>{mu.bowler}</td>
                  <td className={styles.num}>{mu.runs}</td>
                  <td className={styles.num}>{mu.balls}</td>
                  <td className={styles.num}>{mu.dismissals}</td>
                  <td className={styles.num}>{mu.strike_rate.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {analytics.turning_points.length > 0 && (
        <div className={styles.turningWrap}>
          <h4 className={styles.blockTitle}>
            <Flame size={14} aria-hidden="true" /> Key Turning Points
          </h4>
          <ul className={styles.tpList}>
            {analytics.turning_points.slice(0, 4).map((tp, idx) => (
              <li key={idx} className={styles.tpItem}>
                <span className={styles.tpTag}>{tp.over_ball}</span>
                <div>
                  <strong>{tp.title}</strong>
                  <p>{tp.detail}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
