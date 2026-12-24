import { ChevronLeft } from "lucide-react";
import { StatusBadge } from "../shared";
import { getTeamMeta } from "../../utils/teamColors";
import type { MatchInfo } from "../../types";
import styles from "./MatchesStrip.module.css";

export interface MatchesStripProps {
  matches: MatchInfo[];
  selectedId: string;
  onSelect: (matchId: string) => void;
  onBackHome?: () => void;
}

export function MatchesStrip({ matches, selectedId, onSelect, onBackHome }: MatchesStripProps) {
  return (
    <div className={styles.bar}>
      <div className={styles.inner}>
        {onBackHome && (
          <button type="button" className={styles.homeBtn} onClick={onBackHome}>
            <ChevronLeft size={14} aria-hidden="true" />
            <span>Matches</span>
          </button>
        )}
        <nav className={styles.strip} aria-label="Live matches ticker">
          {matches.map((m) => {
            const active = m.id === selectedId;
            const isLive = m.status === "live";
            const bat = getTeamMeta(m.batting_team);
            const bowl = getTeamMeta(m.bowling_team);
            return (
              <button
                key={m.id}
                type="button"
                className={`${styles.item} ${active ? styles.active : ""}`}
                onClick={() => onSelect(m.id)}
                aria-current={active ? "true" : undefined}
              >
                <StatusBadge status={m.status} compact />
                <span className={styles.line}>
                  <strong>{bat.code}</strong>{" "}
                  <span className={styles.score}>
                    {isLive || m.score.legal_balls > 0
                      ? `${m.score.runs}/${m.score.wickets} (${m.score.overs})`
                      : "vs"}
                  </span>{" "}
                  <span className={styles.vs}>{bowl.code}</span>
                </span>
              </button>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
