import { useEffect, useRef, useState } from "react";
import { Bell, BellOff, Check, ChevronDown, CloudRain, Share2, Star, Trophy, Zap } from "lucide-react";
import { usePreferences } from "../../features/prefs/PreferencesContext";
import { DataSourceBadge, StatusBadge, TeamBadge } from "../shared";
import { getBallOutcome } from "../../utils/cricket";
import { getTeamMeta } from "../../utils/teamColors";
import type { BallEvent, MatchInfo, ScorecardData, WsConnectionState } from "../../types";
import styles from "./Scoreboard.module.css";

export interface ScoreboardProps {
  match: MatchInfo | null;
  recentBalls: BallEvent[];
  scorecard?: ScorecardData | null;
  wsStatus: WsConnectionState;
  isOfflineCache?: boolean;
  notificationsEnabled?: boolean;
  onNotice?: (message: string) => void;
  onToggleNotifications?: () => void;
  isFollowed?: boolean;
  onToggleFollow?: () => void;
  isAdmin?: boolean;
  onSimulateBall?: () => void;
  simulating?: boolean;
}

export function Scoreboard({
  match,
  recentBalls,
  scorecard,
  wsStatus,
  isOfflineCache = false,
  notificationsEnabled = false,
  onNotice,
  onToggleNotifications,
  isFollowed = false,
  onToggleFollow,
  isAdmin = false,
  onSimulateBall,
  simulating = false,
}: ScoreboardProps) {
  const { t } = usePreferences();
  const [copyError, setCopyError] = useState(false);
  const [copied, setCopied] = useState(false);
  const copiedTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (copiedTimerRef.current !== null) window.clearTimeout(copiedTimerRef.current);
    };
  }, []);

  if (!match) {
    return (
      <section className={styles.card} aria-label="Live scoreboard loading">
        <div className={styles.skeletonLineWide} />
        <div className={styles.skeletonScore} />
        <div className={styles.skeletonLineShort} />
      </section>
    );
  }

  const currentBalls = recentBalls.filter(
    (b) => b.cycle === match.current_cycle && b.innings === match.current_innings,
  );
  const lastBall = currentBalls[currentBalls.length - 1];
  const score = match.score;
  const batMeta = getTeamMeta(match.batting_team);
  const bowlMeta = getTeamMeta(match.bowling_team);

  const activeInn = scorecard?.innings.find((i) => i.innings_number === match.current_innings);
  const strikerStat = lastBall
    ? activeInn?.batting.find((b) => b.name === lastBall.striker)
    : undefined;
  const nonStrikerStat = lastBall
    ? activeInn?.batting.find((b) => b.name === lastBall.non_striker)
    : undefined;
  const bowlerStat = lastBall
    ? activeInn?.bowling.find((bw) => bw.name === lastBall.bowler)
    : undefined;
  const partnership = activeInn?.partnership ?? null;
  const winProb = activeInn?.win_probability ?? null;
  const projected = activeInn?.projected_score ?? null;

  const isTest = match.format === "TEST" || match.format === "FIRST_CLASS";
  const allInningsRows =
    (scorecard?.innings?.length ?? 0) > 0
      ? scorecard!.innings.map((i) => ({
          num: i.innings_number,
          battingTeam: i.batting_team,
          runs: i.total_runs,
          wickets: i.wickets,
          overs: i.overs,
          isDeclared: Boolean(i.is_declared),
          isForfeited: Boolean(i.is_forfeited),
          status: i.status,
        }))
      : (match.innings_scores ?? []).map((i) => ({
          num: i.innings_number,
          battingTeam: i.batting_team,
          runs: i.runs,
          wickets: i.wickets,
          overs: i.overs,
          isDeclared: Boolean(i.is_declared),
          isForfeited: Boolean(i.is_forfeited),
          status: i.status,
        }));

  const bpo = match.balls_per_over ?? 6;
  const ballsRemaining =
    score.balls_remaining ??
    (score.target !== null && !isTest
      ? Math.max(0, match.overs_per_innings * bpo - score.legal_balls)
      : null);

  const chasePct =
    score.target && score.target > 0
      ? Math.min(100, Math.round((score.runs / score.target) * 100))
      : null;

  // Group recent balls by over for scannable over-by-over ribbon
  const groupedRecent: { over: number; balls: BallEvent[]; runs: number }[] = [];
  for (const b of currentBalls) {
    let grp = groupedRecent[groupedRecent.length - 1];
    if (!grp || grp.over !== b.over) {
      grp = { over: b.over, balls: [], runs: 0 };
      groupedRecent.push(grp);
    }
    grp.balls.push(b);
    grp.runs += b.total_runs;
  }

  const teamScore = (team: string) => {
    const batting = team === match.batting_team;
    const previous = allInningsRows.filter((row) => row.battingTeam === team).pop();
    const value = match.status === "upcoming" ? undefined : batting ? score : previous;
    return (
      <div className={styles.side}>
        <div className={styles.sideTitle}>
          <TeamBadge teamName={team} iconOnly />
          <strong>{team}</strong>
        </div>
        {value ? (
          <div>
            <b>
              {value.runs}
              <span>/</span>
              {value.wickets}
            </b>{" "}
            <small>{value.overs} ov</small>
          </div>
        ) : (
          <small>{match.status === "upcoming" ? "Scheduled" : "Yet to bat"}</small>
        )}
      </div>
    );
  };

  const handleShare = async () => {
    setCopyError(false);
    const line =
      score.target !== null
        ? `${batMeta.code} ${score.runs}/${score.wickets} (${score.overs}) chasing ${score.target} vs ${bowlMeta.code} | Need ${score.runs_required ?? 0} off ${ballsRemaining ?? 0} balls — Krikbuzz Live`
        : `${batMeta.code} ${score.runs}/${score.wickets} (${score.overs}) vs ${bowlMeta.code} | CRR ${score.run_rate.toFixed(2)} — Krikbuzz Live`;
    try {
      await navigator.clipboard.writeText(line);
      onNotice?.("Score copied to clipboard");
      setCopied(true);
      if (copiedTimerRef.current !== null) window.clearTimeout(copiedTimerRef.current);
      copiedTimerRef.current = window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopyError(true);
    }
  };

  return (
    <section className={styles.card} aria-label="Live match scoreboard">
      {/* Masthead meta row */}
      <div className={styles.topRow}>
        <div className={styles.metaLeft}>
          <StatusBadge status={match.status} />
          <span className={styles.formatText}>{match.format ?? "T20"}</span>
          <DataSourceBadge source={match.data_source} compact />
          {isTest && (match.max_days ?? 1) > 1 && (
            <span className={styles.formatText}>
              Day {match.current_day ?? 1} · S{match.current_session ?? 1}
            </span>
          )}
          <span className={styles.venueLine}>
            {match.series_name ? (
              <>
                <Trophy size={12} aria-hidden="true" /> {match.series_name} ·{" "}
              </>
            ) : null}
            {match.venue ?? match.name}
          </span>
          {wsStatus === "reconnecting" && <span className={styles.wsAlert}>{t.reconnecting}…</span>}
          {(wsStatus === "offline" || isOfflineCache) && (
            <span className={styles.wsAlert}>{t.offline}</span>
          )}
        </div>

        <div className={styles.actions}>
          {onToggleFollow && (
            <button
              type="button"
              className={styles.actionBtn}
              onClick={onToggleFollow}
              aria-pressed={isFollowed}
              title={isFollowed ? "Unfollow match" : "Follow match"}
            >
              <Star size={13} fill={isFollowed ? "currentColor" : "none"} />
              <span>{isFollowed ? "Following" : "Follow"}</span>
            </button>
          )}
          <button
            type="button"
            className={styles.actionBtn}
            onClick={() => void handleShare()}
            title="Copy live score summary"
          >
            {copied ? <Check size={13} /> : <Share2 size={13} />}
            <span>{copied ? "Copied" : "Share"}</span>
          </button>
          {onToggleNotifications && (
            <button
              type="button"
              className={styles.actionBtn}
              onClick={onToggleNotifications}
              aria-pressed={notificationsEnabled}
            >
              {notificationsEnabled ? <Bell size={13} /> : <BellOff size={13} />}
              <span>{notificationsEnabled ? t.alertsOn : t.wicketAlerts}</span>
            </button>
          )}
          {isAdmin && onSimulateBall && (
            <button
              type="button"
              className={styles.adminBtn}
              onClick={onSimulateBall}
              disabled={simulating}
            >
              <Zap size={13} aria-hidden="true" />
              <span>{simulating ? t.bowling : t.bowlBall}</span>
            </button>
          )}
        </div>
      </div>

      {/* Primary Broadcast Scoreline — Dynamic Multi-Innings (supports Test 4-inn & Limited-Overs) */}
      {copyError && (
        <p role="alert">Could not copy the score. Allow clipboard access and try again.</p>
      )}
      <div className={styles.duel} aria-live="polite">
        {teamScore(match.team_a)}
        <span className={styles.versus}>vs</span>
        {teamScore(match.team_b)}
      </div>
      <div className={styles.situation}>
        <strong>
          {(match.status !== "live" && match.result_text) ||
            match.lead_deficit_text ||
            (match.status === "upcoming"
              ? match.name
              : score.target !== null && ballsRemaining !== null
                ? `${batMeta.code} need ${score.runs_required ?? 0} from ${ballsRemaining} balls`
                : `${match.batting_team} batting`)}
        </strong>
        {match.status === "live" && <span>CRR {score.run_rate.toFixed(2)}</span>}
      </div>
      <details className={styles.breakdown}>
        <summary className={styles.breakdownSummary}>
          <span>Match details</span>
          <ChevronDown size={14} className={styles.breakdownChevron} aria-hidden="true" />
        </summary>
        <div className={styles.breakdownBody}>
          <div className={styles.scoreBand}>
            <div className={styles.scoreLeft} aria-live="polite" aria-atomic="true">
              <div className={styles.inningsStrip}>
                {allInningsRows.length === 0 ? (
                  <div className={`${styles.innRow} ${styles.innRowActive}`}>
                    <span className={styles.innLabel}>1st</span>
                    <TeamBadge teamName={match.batting_team} size="sm" />
                    <span className={styles.battingTeam}>{match.batting_team}</span>
                    <span className={styles.innScoreGroup}>
                      <span className={styles.runsWickets}>
                        {score.runs}/{score.wickets}
                      </span>
                      <span className={styles.overs}>({score.overs} ov)</span>
                    </span>
                  </div>
                ) : (
                  allInningsRows.map((row) => (
                    <div
                      key={row.num}
                      className={`${styles.innRow} ${
                        row.num === match.current_innings ? styles.innRowActive : styles.innRowDone
                      }`}
                    >
                      <span className={styles.innLabel}>
                        {row.num === 1
                          ? "1st"
                          : row.num === 2
                            ? "2nd"
                            : row.num === 3
                              ? "3rd"
                              : `${row.num}th`}
                      </span>
                      <TeamBadge teamName={row.battingTeam} size="sm" />
                      <span className={styles.battingTeam}>{row.battingTeam}</span>
                      <span className={styles.innScoreGroup}>
                        <span
                          className={
                            row.num === match.current_innings
                              ? styles.runsWickets
                              : styles.innDoneScore
                          }
                        >
                          {row.runs}/{row.wickets}
                          {row.isDeclared ? "d" : row.isForfeited ? "f" : ""}
                        </span>
                        <span className={styles.overs}>
                          ({row.overs} {match.format === "HUNDRED" ? "sets" : "ov"})
                        </span>
                      </span>
                    </div>
                  ))
                )}
              </div>

            {match.dls_applied && (
              <p className={styles.tossCopy}>
                <CloudRain size={12} aria-hidden="true" /> DLS Applied: Revised target{" "}
                <strong>{match.revised_target ?? score.target}</strong> in{" "}
                <strong>{match.revised_overs ?? match.overs_per_innings}</strong> overs (estimate)
              </p>
            )}

            {match.lead_deficit_text && (
              <p className={styles.chaseCopy}>
                <strong>{match.lead_deficit_text}</strong>
                {match.weather_note ? ` · ${match.weather_note}` : ""}
              </p>
            )}

            {!match.lead_deficit_text && score.target !== null ? (
              <div className={styles.chaseBlock}>
                <p className={styles.chaseCopy}>
                  {t.target} <strong>{score.target}</strong> · {match.batting_team} {t.need}{" "}
                  <strong>{score.runs_required ?? 0}</strong> {t.runs}
                  {ballsRemaining !== null && (
                    <span>
                      {" "}
                      off <strong>{ballsRemaining}</strong> balls
                    </span>
                  )}
                  {score.required_run_rate !== null && (
                    <span> · RRR {score.required_run_rate.toFixed(2)}</span>
                  )}
                </p>
                {chasePct !== null && (
                  <div
                    className={styles.chaseTrack}
                    role="progressbar"
                    aria-valuenow={chasePct}
                    aria-valuemin={0}
                    aria-valuemax={100}
                  >
                    <div
                      className={styles.chaseFill}
                      style={{ width: `${chasePct}%`, backgroundColor: batMeta.color }}
                    />
                  </div>
                )}
              </div>
            ) : (
              match.toss_winner && (
                <p className={styles.tossCopy}>
                  {t.toss}: {match.toss_winner} {t.electedTo} {match.toss_decision ?? "bat"}
                  {match.player_of_match_name ? ` · Last POTM: ${match.player_of_match_name}` : ""}
                </p>
              )
            )}
          </div>

          {/* Inline hairline-divided KPIs (no nested boxes, no Seq # DB leak) */}
          <div className={styles.kpiStrip}>
            <div className={styles.kpi}>
              <span className={styles.kpiLabel}>CRR</span>
              <span className={styles.kpiVal}>{score.run_rate.toFixed(2)}</span>
            </div>
            {score.required_run_rate !== null ? (
              <div className={styles.kpi}>
                <span className={styles.kpiLabel}>RRR</span>
                <span className={styles.kpiVal}>{score.required_run_rate.toFixed(2)}</span>
              </div>
            ) : projected !== null ? (
              <div className={styles.kpi}>
                <span className={styles.kpiLabel}>PROJ</span>
                <span className={styles.kpiVal}>{projected}</span>
              </div>
            ) : null}
            <div className={styles.kpi}>
              <span className={styles.kpiLabel}>
                {match.format === "HUNDRED" ? "BALLS" : "OV"}
              </span>
              <span className={styles.kpiVal}>
                {match.format === "HUNDRED"
                  ? `${score.legal_balls}/100`
                  : match.overs_per_innings > 0
                    ? `${score.overs}/${match.overs_per_innings}`
                    : score.overs}
              </span>
            </div>
          </div>
        </div>

        {/* Live Win Probability Bar (supports 3-outcome Test Win/Draw/Loss!) */}
        {winProb && score.legal_balls > 0 && (
          <div className={styles.probRow} aria-label="Live win probability estimate">
            <div className={styles.probLabels}>
              <span>
                <strong>{batMeta.code}</strong> {winProb.batting_pct}%
              </span>
              <span className={styles.probCaption}>
                {winProb.draw_pct && winProb.draw_pct > 0
                  ? `Draw ${winProb.draw_pct}% · Model Estimate`
                  : "Win Probability (Estimate)"}
              </span>
              <span>
                {winProb.bowling_pct}% <strong>{bowlMeta.code}</strong>
              </span>
            </div>
            <div className={styles.probTrack}>
              <div
                className={styles.probLeft}
                style={{ width: `${winProb.batting_pct}%`, backgroundColor: batMeta.color }}
              />
              {winProb.draw_pct && winProb.draw_pct > 0 ? (
                <div
                  style={{ width: `${winProb.draw_pct}%`, backgroundColor: "var(--border-strong)" }}
                />
              ) : null}
              <div
                className={styles.probRight}
                style={{ width: `${winProb.bowling_pct}%`, backgroundColor: bowlMeta.color }}
              />
            </div>
          </div>
        )}

          {/* Crease + Partnership Split Row */}
          {lastBall && (
            <div className={styles.creaseBand}>
              <div className={styles.creaseRow}>
                <div className={styles.creaseCol}>
                  <span className={styles.creaseItem}>
                    <strong>{lastBall.striker}*</strong>{" "}
                    {strikerStat && (
                      <span className={styles.miniNum}>
                        {strikerStat.runs} ({strikerStat.balls}) · SR{" "}
                        {strikerStat.strike_rate.toFixed(0)}
                      </span>
                    )}
                  </span>
                  <span className={styles.creaseSep}>|</span>
                  <span className={styles.creaseItem}>
                    {lastBall.non_striker}{" "}
                    {nonStrikerStat && (
                      <span className={styles.miniNum}>
                        {nonStrikerStat.runs} ({nonStrikerStat.balls})
                      </span>
                    )}
                  </span>
                </div>

                {partnership && partnership.balls > 0 && (
                  <div className={styles.partnerWrap}>
                    <span className={styles.miniLabel}>
                      P&apos;ship <strong>{partnership.runs}</strong> ({partnership.balls})
                    </span>
                    {partnership.batters.length === 2 && partnership.runs > 0 && (
                      <div className={styles.partnerTrack} aria-hidden="true">
                        <div
                          className={styles.partnerA}
                          style={{
                            width: `${Math.round((partnership.batters[0].runs / Math.max(1, partnership.runs)) * 100)}%`,
                          }}
                        />
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className={styles.creaseCol}>
                <span className={styles.miniLabel}>{t.bowler}:</span>{" "}
                <span className={styles.creaseItem}>
                  <strong>{lastBall.bowler}</strong>{" "}
                  {bowlerStat && (
                    <span className={styles.miniNum}>
                      {bowlerStat.wickets}-{bowlerStat.runs_conceded} ({bowlerStat.overs})
                    </span>
                  )}
                </span>
              </div>
            </div>
          )}

          {groupedRecent.length > 1 && (
            <div className={styles.pastOvers}>
              {groupedRecent
                .slice(0, -1)
                .reverse()
                .map((group) => (
                  <div key={group.over} className={styles.pastOverRow}>
                    <span className={styles.overLabel}>OV {group.over}</span>
                    <div className={styles.pastOverBalls}>
                      {group.balls.map((b) => {
                        const badge = getBallOutcome(b);
                        return (
                          <span
                            key={b.id}
                            className={`${styles.ballCircleSm} ${styles[badge.tone]}`}
                            title={`Over ${b.over - 1}.${b.ball} — ${b.bowler} to ${b.striker}`}
                          >
                            {badge.label}
                          </span>
                        );
                      })}
                    </div>
                    <span className={styles.overSum}>{group.runs} runs</span>
                  </div>
                ))}
            </div>
          )}
        </div>
      </details>
      <div className={styles.ribbonRow} aria-label="Recent deliveries by over">
        {groupedRecent.length === 0 ? (
          <span className={styles.emptyTicker}>{t.noDeliveries}</span>
        ) : (
          groupedRecent.slice(-1).map((grp) => (
            <div key={grp.over} className={styles.overGroup}>
              <span className={styles.overLabel}>OV {grp.over}</span>
              <div className={styles.overBalls}>
                {grp.balls.map((b) => {
                  const badge = getBallOutcome(b);
                  return (
                    <span
                      key={b.id}
                      className={`${styles.ballCircle} ${styles[badge.tone]}`}
                      title={`Over ${b.over - 1}.${b.ball} — ${b.bowler} to ${b.striker}`}
                    >
                      {badge.label}
                    </span>
                  );
                })}
                {Array.from(
                  { length: Math.max(0, bpo - grp.balls.filter((b) => b.is_legal).length) },
                  (_, i) => (
                    <span key={i} aria-hidden="true" className={styles.unbowled} />
                  ),
                )}
              </div>
              <span className={styles.overSum}>{grp.runs} runs</span>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
