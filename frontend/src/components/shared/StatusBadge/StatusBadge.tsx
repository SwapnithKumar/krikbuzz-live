import { usePreferences } from "../../../features/prefs/PreferencesContext";
import styles from "./StatusBadge.module.css";

export interface StatusBadgeProps {
  status: string;
  compact?: boolean;
}

export function StatusBadge({ status, compact = false }: StatusBadgeProps) {
  const { t } = usePreferences();
  const isLive = status === "live";
  const isUpcoming = status === "upcoming";
  const label = status === "innings_break" ? t.paused : isLive ? t.live : isUpcoming ? t.upcoming : t.completed;

  return (
    <span
      className={`${styles.badge} ${compact ? styles.compact : ""} ${
        isLive ? styles.live : isUpcoming ? styles.upcoming : styles.done
      }`}
    >
      {isLive && !compact && <span className={styles.dot} aria-hidden="true" />}
      {label}
    </span>
  );
}
