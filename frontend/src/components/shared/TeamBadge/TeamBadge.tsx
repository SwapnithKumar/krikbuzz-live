import { getTeamMeta } from "../../../utils/teamColors";
import styles from "./TeamBadge.module.css";

export interface TeamBadgeProps {
  teamName: string;
  size?: "sm" | "md";
}

export function TeamBadge({ teamName, size = "md" }: TeamBadgeProps) {
  const meta = getTeamMeta(teamName);
  return (
    <span
      className={`${styles.badge} ${size === "sm" ? styles.sm : styles.md}`}
      style={{ backgroundColor: meta.color, color: meta.textColor }}
      aria-hidden="true"
    >
      {meta.code}
    </span>
  );
}
