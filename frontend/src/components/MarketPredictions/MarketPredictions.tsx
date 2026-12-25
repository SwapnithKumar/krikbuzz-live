import { useState } from "react";
import { Check, Loader2, Lock, Trophy } from "lucide-react";
import { ApiError, api } from "../../services/api";
import type { MarketPredictionRecord, PredictionMarket } from "../../types";
import styles from "./MarketPredictions.module.css";

export interface MarketPredictionsProps {
  matchId: string;
  currentInnings?: number;
  markets: PredictionMarket[];
  myPicks: MarketPredictionRecord[];
  disclaimer?: string;
  token: string | null;
  onRequireAuth: () => void;
  onSubmitted: () => void;
}

export function MarketPredictions({
  matchId,
  currentInnings,
  markets,
  myPicks,
  disclaimer,
  token,
  onRequireAuth,
  onSubmitted,
}: MarketPredictionsProps) {
  const [submitting, setSubmitting] = useState<{ market: string; option: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const pickByMarket = new Map(myPicks.map((p) => [p.market_type, p]));

  const handlePick = async (marketType: string, selection: string) => {
    if (!token) {
      onRequireAuth();
      return;
    }
    setSubmitting({ market: marketType, option: selection });
    setError(null);
    try {
      await api.submitMarketPrediction(
        matchId,
        { market_type: marketType, selection, innings: currentInnings },
        token,
      );
      onSubmitted();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save prediction.");
    } finally {
      setSubmitting(null);
    }
  };

  return (
    <section className={styles.wrap} aria-label="Match prediction markets">
      <div className={styles.header}>
        <h4>
          <Trophy size={14} aria-hidden="true" /> Match Calls
        </h4>
        <span className={styles.sub}>{disclaimer ?? "Free fan engagement only."}</span>
      </div>

      {error && (
        <div className={styles.error} role="alert">
          {error}
        </div>
      )}

      <div className={styles.list}>
        {markets.map((m) => {
          const mine = pickByMarket.get(m.market_type);
          return (
            <div key={m.market_type} className={styles.card}>
              <div className={styles.cardHead}>
                <span className={styles.title}>{m.title}</span>
                <span className={styles.pts}>
                  {m.locked ? <Lock size={11} aria-hidden="true" /> : null} +{m.points} pts
                </span>
              </div>
              <div className={styles.options}>
                {m.options.slice(0, 6).map((opt) => {
                  const isMine = mine?.selection === opt;
                  const isSavingThis =
                    submitting?.market === m.market_type && submitting?.option === opt;
                  return (
                    <button
                      key={opt}
                      type="button"
                      disabled={
                        Boolean(mine) || m.locked || submitting?.market === m.market_type
                      }
                      className={`${styles.optBtn} ${isMine ? styles.optSelected : ""} ${
                        isSavingThis ? styles.optPending : ""
                      }`}
                      onClick={() => void handlePick(m.market_type, opt)}
                    >
                      {isSavingThis ? (
                        <Loader2 size={12} className={styles.spin} aria-hidden="true" />
                      ) : isMine ? (
                        <Check size={12} aria-hidden="true" />
                      ) : null}
                      <span>{isSavingThis ? `Saving ${opt}…` : opt}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
