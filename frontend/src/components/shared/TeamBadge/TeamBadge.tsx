import { getTeamMeta } from "../../../utils/teamColors";
import styles from "./TeamBadge.module.css";

export interface TeamBadgeProps {
  teamName: string;
  size?: "sm" | "md";
  iconOnly?: boolean;
}

function CountryFlag({ code, size = "md" }: { code: string; size?: "sm" | "md" }) {
  const cls = size === "sm" ? styles.flagSm : styles.flagLg;
  switch (code) {
    case "IND":
      return (
        <svg className={cls} viewBox="0 0 24 16" aria-hidden="true">
          <rect width="24" height="5.33" y="0" fill="#FF9933" />
          <rect width="24" height="5.34" y="5.33" fill="#FFFFFF" />
          <rect width="24" height="5.33" y="10.67" fill="#138808" />
          <circle cx="12" cy="8" r="2.1" fill="none" stroke="#000080" strokeWidth="0.7" />
          <circle cx="12" cy="8" r="0.5" fill="#000080" />
        </svg>
      );
    case "AUS":
      return (
        <svg className={cls} viewBox="0 0 24 16" aria-hidden="true">
          <rect width="24" height="16" fill="#012169" />
          <rect width="10" height="8" fill="#012169" />
          <path d="M0 0 L10 8 M10 0 L0 8" stroke="#FFFFFF" strokeWidth="1.2" />
          <path d="M0 0 L10 8 M10 0 L0 8" stroke="#C8102E" strokeWidth="0.6" />
          <path d="M5 0 V8 M0 4 H10" stroke="#FFFFFF" strokeWidth="1.8" />
          <path d="M5 0 V8 M0 4 H10" stroke="#C8102E" strokeWidth="1" />
          <circle cx="5" cy="12" r="1.2" fill="#FFFFFF" />
          <circle cx="17" cy="4" r="0.9" fill="#FFFFFF" />
          <circle cx="20" cy="7" r="0.9" fill="#FFFFFF" />
          <circle cx="17" cy="10" r="0.9" fill="#FFFFFF" />
          <circle cx="15" cy="7" r="0.7" fill="#FFFFFF" />
        </svg>
      );
    case "ENG":
      return (
        <svg className={cls} viewBox="0 0 24 16" aria-hidden="true">
          <rect width="24" height="16" fill="#FFFFFF" />
          <path d="M12 0 V16 M0 8 H24" stroke="#CE1124" strokeWidth="3.2" />
        </svg>
      );
    case "SA":
      return (
        <svg className={cls} viewBox="0 0 24 16" aria-hidden="true">
          <rect width="24" height="8" y="0" fill="#E03C31" />
          <rect width="24" height="8" y="8" fill="#001489" />
          <path d="M0 0 L11 8 L0 16 Z" fill="#000000" />
          <path d="M0 0 L11 8 L0 16" fill="none" stroke="#FFB81C" strokeWidth="1.6" />
          <path d="M0 0 L12 8 L24 8 M0 16 L12 8" fill="none" stroke="#FFFFFF" strokeWidth="3.2" />
          <path d="M0 0 L12 8 L24 8 M0 16 L12 8" fill="none" stroke="#007749" strokeWidth="2.1" />
        </svg>
      );
    case "NZ":
      return (
        <svg className={cls} viewBox="0 0 24 16" aria-hidden="true">
          <rect width="24" height="16" fill="#00247D" />
          <path d="M0 0 L10 8 M10 0 L0 8" stroke="#FFFFFF" strokeWidth="1.2" />
          <path d="M5 0 V8 M0 4 H10" stroke="#FFFFFF" strokeWidth="1.8" />
          <path d="M5 0 V8 M0 4 H10" stroke="#CC142B" strokeWidth="1" />
          <circle cx="18" cy="3.5" r="0.9" fill="#CC142B" stroke="#FFFFFF" strokeWidth="0.4" />
          <circle cx="20.5" cy="7" r="0.9" fill="#CC142B" stroke="#FFFFFF" strokeWidth="0.4" />
          <circle cx="18" cy="12" r="1" fill="#CC142B" stroke="#FFFFFF" strokeWidth="0.4" />
          <circle cx="15.5" cy="7" r="0.8" fill="#CC142B" stroke="#FFFFFF" strokeWidth="0.4" />
        </svg>
      );
    case "PAK":
      return (
        <svg className={cls} viewBox="0 0 24 16" aria-hidden="true">
          <rect width="6" height="16" x="0" fill="#FFFFFF" />
          <rect width="18" height="16" x="6" fill="#01411C" />
          <circle cx="15" cy="8" r="4" fill="#FFFFFF" />
          <circle cx="16.3" cy="7.2" r="3.4" fill="#01411C" />
          <circle cx="17.8" cy="6.4" r="0.9" fill="#FFFFFF" />
        </svg>
      );
    default:
      return (
        <svg className={cls} viewBox="0 0 24 16" aria-hidden="true">
          <rect width="24" height="16" rx="2" fill="#334155" />
          <circle cx="12" cy="8" r="4.5" fill="none" stroke="#ffffff" strokeWidth="1.5" />
          <path d="M9.5 4.5 Q12 8 9.5 11.5 M14.5 4.5 Q12 8 14.5 11.5" fill="none" stroke="#ffffff" strokeWidth="1" />
        </svg>
      );
  }
}

export function TeamBadge({ teamName, size = "md" }: TeamBadgeProps) {
  const meta = getTeamMeta(teamName);
  return <CountryFlag code={meta.code} size={size} />;
}
