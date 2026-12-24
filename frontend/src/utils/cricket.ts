import type { BallEvent } from "../types";

export type BallTone = "wicket" | "extra" | "six" | "four" | "runs" | "dot";

export interface BallOutcomeMeta {
  label: string;
  tone: BallTone;
}

/** Single source of truth for cricket delivery badge label & visual tone. */
export function getBallOutcome(ball: BallEvent): BallOutcomeMeta {
  if (ball.wicket) return { label: "W", tone: "wicket" };
  if (ball.extra_type === "wide") return { label: `${ball.extras}Wd`, tone: "extra" };
  if (ball.extra_type === "no_ball") return { label: `${ball.total_runs}Nb`, tone: "extra" };
  if (ball.extra_type === "bye") return { label: `${ball.extras}B`, tone: "extra" };
  if (ball.extra_type === "leg_bye") return { label: `${ball.extras}Lb`, tone: "extra" };
  if (ball.batter_runs === 6) return { label: "6", tone: "six" };
  if (ball.batter_runs === 4) return { label: "4", tone: "four" };
  if (ball.batter_runs === 0) return { label: "0", tone: "dot" };
  return { label: String(ball.batter_runs), tone: "runs" };
}

export function getInitials(name: string, maxChars = 2): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, maxChars).toUpperCase();
  return parts
    .slice(0, maxChars)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("");
}

export function getSpeechLocale(lang: string): string {
  const map: Record<string, string> = {
    hi: "hi-IN",
    te: "te-IN",
    ta: "ta-IN",
    kn: "kn-IN",
    en: "en-IN",
  };
  return map[lang] ?? "en-IN";
}
