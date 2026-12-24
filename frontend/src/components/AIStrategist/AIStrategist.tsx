import { Brain, Calculator, CheckCircle2, Lightbulb, Sparkles } from "lucide-react";
import type { StrategistReport } from "../../types";
import styles from "./AIStrategist.module.css";

export interface AIStrategistProps {
  report: StrategistReport | null;
  loading?: boolean;
}

export function AIStrategist({ report, loading = false }: AIStrategistProps) {
  if (loading) {
    return (
      <section className={styles.wrap} aria-label="Loading AI Cricket Strategist">
        <div className={styles.skeletonHeader}>
          <span className={styles.eyebrow}>
            <Brain size={12} aria-hidden="true" /> Preparing match insights…
          </span>
          <div className={`${styles.skelLine} ${styles.skelTitle}`} />
        </div>
        <div className={styles.grid}>
          <div className={styles.skelBlock} />
          <div className={styles.skelBlock} />
          <div className={styles.skelBlock} />
          <div className={styles.skelBlock} />
        </div>
      </section>
    );
  }
  if (!report) {
    return <div className={styles.empty}>AI strategy insights will appear here shortly.</div>;
  }

  return (
    <section className={styles.wrap} aria-label="AI Cricket Strategist briefing">
      <header className={styles.header}>
        <div>
          <span className={styles.eyebrow}>
            <Brain size={12} aria-hidden="true" /> Match analysis
          </span>
          <h3 className={styles.headline}>{report.headline}</h3>
        </div>
      </header>

      {report.direct_answer && <p className={styles.direct}>{report.direct_answer}</p>}

      <div className={styles.grid}>
        <div className={`${styles.block} ${styles.verified}`}>
          <h4>
            <CheckCircle2 size={13} aria-hidden="true" /> Match stats
          </h4>
          <ul>
            {report.verified_stats.map((s, idx) => (
              <li key={idx}>{s}</li>
            ))}
          </ul>
        </div>

        <div className={`${styles.block} ${styles.calculated}`}>
          <h4>
            <Calculator size={13} aria-hidden="true" /> Calculated Insights
          </h4>
          <ul>
            {report.calculated_insights.map((s, idx) => (
              <li key={idx}>{s}</li>
            ))}
          </ul>
        </div>

        <div className={`${styles.block} ${styles.estimate}`}>
          <h4>
            <Sparkles size={13} aria-hidden="true" /> Model Estimates
          </h4>
          <ul>
            {report.model_estimates.map((s, idx) => (
              <li key={idx}>{s}</li>
            ))}
          </ul>
        </div>

        <div className={`${styles.block} ${styles.tactical}`}>
          <h4>
            <Lightbulb size={13} aria-hidden="true" /> Tactical Suggestions
          </h4>
          <ul>
            {report.tactical_suggestions.map((s, idx) => (
              <li key={idx}>{s}</li>
            ))}
          </ul>
        </div>
      </div>

      <p className={styles.disclaimer}>{report.disclaimer}</p>
    </section>
  );
}
