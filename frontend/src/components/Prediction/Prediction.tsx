import { useState } from "react";
import { CheckCircle2, Loader2, Lock, Target } from "lucide-react";
import { ApiError, api } from "../../services/api";
import type { MatchInfo, PredictionBucket, PredictionRecord } from "../../types";
import styles from "./Prediction.module.css";

export interface PredictionProps {
  match: MatchInfo | null;
  token: string | null;
  myPredictions: PredictionRecord[];
  totalPoints: number;
  exactHits: number;
  currentOverStarted?: boolean;
  onRequireAuth: () => void;
  onSubmitted: () => void;
}

const BUCKETS: { value: PredictionBucket; label: string; hint: string }[] = [
  { value: "0-5", label: "0–5 Runs", hint: "Tight / wicket over" },
  { value: "6-10", label: "6–10 Runs", hint: "Balanced over" },
  { value: "11+", label: "11+ Runs", hint: "Big boundary over" },
];

export function Prediction({
  match,
  token,
  myPredictions,
  totalPoints,
  exactHits,
  currentOverStarted = false,
  onRequireAuth,
  onSubmitted,
}: PredictionProps) {
  const [selected, setSelected] = useState<PredictionBucket>("6-10");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  const targetOver = match?.next_predictable_over ?? 1;
  const targetInnings = match?.current_innings ?? 1;
  const ballsPerOver = match?.format === "HUNDRED" ? 5 : 6;
  const matchEnded =
    match?.status === "completed" ||
    match?.status === "abandoned" ||
    match?.status === "no_result";
  const overAlreadyStarted =
    Boolean(match) &&
    (currentOverStarted ||
      targetOver < (match?.current_over ?? 1) ||
      (match?.score.legal_balls ?? 0) > (targetOver - 1) * ballsPerOver);
  const isTargetLocked = matchEnded || overAlreadyStarted;

  const existingForTarget = myPredictions.find(
    (p) =>
      match &&
      p.cycle === match.current_cycle &&
      p.innings === targetInnings &&
      p.over === targetOver,
  );

  const handleSubmit = async () => {
    if (!match) return;
    if (!token) {
      onRequireAuth();
      return;
    }
    setSubmitting(true);
    setFeedback(null);
    try {
      await api.submitPrediction(
        match.id,
        { innings: targetInnings, over: targetOver, bucket: selected },
        token,
      );
      setFeedback({
        kind: "ok",
        text: `Locked in "${selected}" for Over ${targetOver}! Scored when the over ends.`,
      });
      onSubmitted();
    } catch (err) {
      const msg =
        err instanceof ApiError ? err.message : "Could not submit prediction. Please try again.";
      setFeedback({ kind: "err", text: msg });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className={styles.card} aria-label="Over predictions">
      <header className={styles.header}>
        <h2 className={styles.title}>
          <Target size={17} aria-hidden="true" />
          Predict Over {targetOver}
        </h2>
        <span className={styles.scoringHint}>Exact: 10 pts · Adjacent: 3 pts</span>
      </header>

      <div className={styles.personalStats}>
        <div className={styles.pStat}>
          <span className={styles.pLabel}>Your Points</span>
          <strong className={styles.pValue}>{totalPoints}</strong>
        </div>
        <div className={styles.pStat}>
          <span className={styles.pLabel}>Exact Hits</span>
          <strong className={styles.pValue}>{exactHits}</strong>
        </div>
      </div>

      {existingForTarget ? (
        <div className={styles.lockedBanner} role="status">
          <Lock size={16} aria-hidden="true" />
          <span>
            You predicted <strong>{existingForTarget.bucket}</strong> for Innings {targetInnings},
            Over {targetOver}. {existingForTarget.status === "scored" ? `Awarded ${existingForTarget.points} pts!` : "Waiting for over to finish."}
          </span>
        </div>
      ) : isTargetLocked ? (
        <div className={styles.lockedBanner} role="status">
          <Lock size={16} aria-hidden="true" />
          <span>
            {matchEnded
              ? "This match has ended; over predictions are closed."
              : `Over ${targetOver} has already started; predictions are locked for this innings.`}
          </span>
        </div>
      ) : (
        <>
          <div className={styles.buckets} role="radiogroup" aria-label="Runs prediction buckets">
            {BUCKETS.map((b) => (
              <button
                key={b.value}
                type="button"
                role="radio"
                aria-checked={selected === b.value}
                className={`${styles.bucketBtn} ${selected === b.value ? styles.bucketActive : ""}`}
                onClick={() => setSelected(b.value)}
              >
                <span className={styles.bucketLabel}>{b.label}</span>
                <span className={styles.bucketHint}>{b.hint}</span>
              </button>
            ))}
          </div>

          <button
            type="button"
            className={styles.submitBtn}
            onClick={handleSubmit}
            disabled={submitting || !match}
          >
            {submitting && <Loader2 size={15} className={styles.spin} aria-hidden="true" />}
            <span>
              {!token
                ? "Sign in to Predict"
                : submitting
                  ? "Submitting…"
                  : `Submit "${selected}" for Over ${targetOver}`}
            </span>
          </button>
        </>
      )}

      {feedback && (
        <p
          className={`${styles.feedback} ${feedback.kind === "ok" ? styles.feedbackOk : styles.feedbackErr}`}
          role={feedback.kind === "err" ? "alert" : "status"}
        >
          {feedback.kind === "ok" && <CheckCircle2 size={14} aria-hidden="true" />}
          {feedback.text}
        </p>
      )}

      {myPredictions.length > 0 && (
        <div className={styles.history}>
          <h3 className={styles.historyTitle}>Recent Predictions</h3>
          <ul className={styles.historyList}>
            {myPredictions.slice(0, 5).map((p) => (
              <li key={p.id} className={styles.historyItem}>
                <span>
                  Inn {p.innings} · Ov {p.over}: <strong>{p.bucket}</strong>
                </span>
                <span
                  className={
                    p.status === "scored"
                      ? p.points === 10
                        ? styles.ptsExact
                        : p.points === 3
                          ? styles.ptsAdj
                          : styles.ptsZero
                      : styles.ptsPending
                  }
                >
                  {p.status === "scored"
                    ? `${p.actual_runs}r (${p.actual_bucket}) · +${p.points}`
                    : "Pending"}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
