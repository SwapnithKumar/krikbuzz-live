import type { BallEvent, MatchInfo, ScorecardData } from "../types";

const SNAPSHOT_KEY = "krikbuzz:offline-snapshot";
const SCORECARD_KEY_PREFIX = "krikbuzz:offline-scorecard:";

export interface OfflineSnapshot {
  match: MatchInfo;
  balls: BallEvent[];
  savedAt: string;
}

export function saveOfflineSnapshot(match: MatchInfo, balls: BallEvent[]): void {
  try {
    const payload: OfflineSnapshot = {
      match,
      balls: balls.slice(-25),
      savedAt: new Date().toISOString(),
    };
    localStorage.setItem(SNAPSHOT_KEY, JSON.stringify(payload));
  } catch {
    // ignore storage quota errors
  }
}

export function loadOfflineSnapshot(): OfflineSnapshot | null {
  try {
    const raw = localStorage.getItem(SNAPSHOT_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as OfflineSnapshot;
  } catch {
    return null;
  }
}

export function saveOfflineScorecard(matchId: string, scorecard: ScorecardData): void {
  try {
    localStorage.setItem(`${SCORECARD_KEY_PREFIX}${matchId}`, JSON.stringify(scorecard));
  } catch {
    // ignore storage quota errors
  }
}

export function loadOfflineScorecard(matchId: string): ScorecardData | null {
  try {
    const raw = localStorage.getItem(`${SCORECARD_KEY_PREFIX}${matchId}`);
    if (!raw) return null;
    return JSON.parse(raw) as ScorecardData;
  } catch {
    return null;
  }
}

export function notifyWicket(ball: BallEvent): void {
  if (typeof window === "undefined" || !("Notification" in window)) return;
  if (Notification.permission !== "granted") return;
  const victim = ball.dismissed_batter ?? ball.striker;
  const overBall = `${ball.over - 1}.${ball.ball}`;
  try {
    new Notification(`WICKET! ${ball.score.runs}/${ball.score.wickets} (${ball.score.overs})`, {
      body: `${overBall}: ${victim} out (${ball.wicket_type ?? "wicket"}) off ${ball.bowler}`,
      tag: `wicket-${ball.match_id}-${ball.seq}`,
    });
  } catch {
    // ignore notification errors in restricted contexts
  }
}
