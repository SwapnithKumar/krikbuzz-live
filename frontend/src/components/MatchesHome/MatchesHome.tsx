import { useMemo, useState } from "react";
import { ArrowRight, MapPin, Search, Star, Trophy } from "lucide-react";
import { usePreferences } from "../../features/prefs/PreferencesContext";
import { DataSourceBadge, StatusBadge, TeamBadge } from "../shared";
import type { MatchInfo, TournamentSummary } from "../../types";
import styles from "./MatchesHome.module.css";

export interface MatchesHomeProps {
  matches: MatchInfo[];
  tournaments?: TournamentSummary[];
  favoriteTeams?: string[];
  loading?: boolean;
  onOpenMatch: (matchId: string) => void;
  onNavigate?: (view: "home" | "tournaments" | "teams" | "players" | "favorites") => void;
}

type FilterKey = "all" | "live" | "innings_break" | "upcoming" | "completed";
type FormatFilter = "ALL" | "T20" | "ODI" | "TEST" | "HUNDRED";

export function MatchesHome({
  matches,
  tournaments = [],
  favoriteTeams = [],
  loading = false,
  onOpenMatch,
  onNavigate,
}: MatchesHomeProps) {
  const { t } = usePreferences();
  const [filter, setFilter] = useState<FilterKey>("all");
  const [formatFilter, setFormatFilter] = useState<FormatFilter>("ALL");
  const [query, setQuery] = useState("");

  const counts = useMemo(
    () => ({
      all: matches.length,
      live: matches.filter((m) => m.status === "live").length,
      paused: matches.filter((m) => m.status === "innings_break").length,
      upcoming: matches.filter((m) => m.status === "upcoming").length,
      completed: matches.filter((m) => m.status === "completed").length,
    }),
    [matches],
  );

  const featuredLive = useMemo(
    () => matches.find((m) => m.status === "live") ?? matches[0] ?? null,
    [matches],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return matches.filter((m) => {
      if (filter !== "all" && m.status !== filter) return false;
      if (formatFilter !== "ALL") {
        const fmt = m.format ?? "T20";
        if (formatFilter === "TEST") {
          if (fmt !== "TEST" && fmt !== "FIRST_CLASS") return false;
        } else if (fmt !== formatFilter) {
          return false;
        }
      }
      if (!q) return true;
      return (
        m.name.toLowerCase().includes(q) ||
        m.team_a.toLowerCase().includes(q) ||
        m.team_b.toLowerCase().includes(q) ||
        (m.venue ?? "").toLowerCase().includes(q) ||
        (m.series_name ?? "").toLowerCase().includes(q) ||
        (m.format ?? "").toLowerCase().includes(q)
      );
    });
  }, [matches, filter, formatFilter, query]);

  return (
    <section className={styles.page} aria-label="Matches listing">
      {/* Featured Live Hero Banner */}
      {featuredLive && !loading && (
        <article className={styles.heroCard} onClick={() => onOpenMatch(featuredLive.id)}>
          <div className={styles.heroTop}>
            <div className={styles.heroBadges}>
              <StatusBadge status={featuredLive.status} />
              <span className={styles.fmtChip}>{featuredLive.format ?? "T20"}</span>
              <DataSourceBadge source={featuredLive.data_source} compact />
              <span className={styles.heroSeries}>
                <Trophy size={12} aria-hidden="true" />{" "}
                {featuredLive.series_name ?? featuredLive.name}
              </span>
            </div>
            <button
              type="button"
              className={styles.heroCta}
              aria-label={`Open ${featuredLive.name}`}
            >
              Match Centre <ArrowRight size={14} aria-hidden="true" />
            </button>
          </div>

          <div className={styles.heroBody}>
            <div>
              <h1 className={styles.heroTitle}>{featuredLive.name}</h1>
              <p className={styles.heroVenue}>
                <MapPin size={13} aria-hidden="true" /> {featuredLive.venue}
                {featuredLive.lead_deficit_text ? ` · ${featuredLive.lead_deficit_text}` : ""}
                {!featuredLive.lead_deficit_text && featuredLive.score.target
                  ? ` · Target ${featuredLive.score.target}`
                  : ""}
              </p>
            </div>
            <div className={styles.heroScoreBlock}>
              <div className={styles.heroTeamScore}>
                <TeamBadge teamName={featuredLive.batting_team} />
                <span className={styles.heroBigScore}>
                  {featuredLive.score.runs}/{featuredLive.score.wickets}
                </span>
                <span className={styles.heroOvers}>
                  ({featuredLive.score.overs} {featuredLive.format === "HUNDRED" ? "sets" : "ov"})
                </span>
              </div>
              <span className={styles.heroRr}>
                CRR {featuredLive.score.run_rate.toFixed(2)}
                {featuredLive.score.required_run_rate
                  ? ` · RRR ${featuredLive.score.required_run_rate.toFixed(2)}`
                  : ""}
              </span>
            </div>
          </div>
        </article>
      )}

      <div className={styles.headerBar}>
        <div className={styles.tabs} role="tablist" aria-label="Filter matches">
          {(
            [
              ["all", "All", counts.all],
              ["live", t.live, counts.live],
              ["innings_break", t.paused, counts.paused],
              ["upcoming", t.upcoming, counts.upcoming],
              ["completed", t.completed, counts.completed],
            ] as const
          ).map(([key, label, count]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={filter === key}
              className={`${styles.tab} ${filter === key ? styles.tabActive : ""}`}
              onClick={() => setFilter(key)}
            >
              {key === "live" && counts.live > 0 && (
                <span className={styles.liveDot} aria-hidden="true" />
              )}
              <span>{label}</span>
              <span className={styles.tabCount}>{count}</span>
            </button>
          ))}
        </div>

        <label className={styles.searchWrap}>
          <Search size={14} aria-hidden="true" />
          <input
            type="search"
            className={styles.searchInput}
            placeholder="Search matches…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
      </div>

      {/* Format Filter Chips */}
      <div className={styles.formatRow} aria-label="Filter by cricket format">
        {(["ALL", "T20", "ODI", "TEST", "HUNDRED"] as const).map((fmt) => (
          <button
            key={fmt}
            type="button"
            className={`${styles.fmtBtn} ${formatFilter === fmt ? styles.fmtBtnActive : ""}`}
            onClick={() => setFormatFilter(fmt)}
          >
            {fmt === "ALL" ? "All Formats" : fmt === "HUNDRED" ? "The Hundred" : fmt}
          </button>
        ))}
      </div>

      {loading ? (
        <div className={styles.grid}>
          {[0, 1, 2].map((i) => (
            <div key={i} className={styles.skeletonCard} />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className={styles.empty}>No matches match your filter right now.</div>
      ) : (
        <div className={styles.grid}>
          {filtered.map((m) => {
            const isLive = m.status === "live";
            const isFavTeam = favoriteTeams.includes(m.team_a) || favoriteTeams.includes(m.team_b);
            const statusNote = isLive
              ? m.lead_deficit_text
                ? m.lead_deficit_text
                : m.score.target !== null
                  ? `${m.batting_team} need ${m.score.runs_required ?? 0} ${t.runs}`
                  : `CRR ${m.score.run_rate.toFixed(2)} · Over ${m.current_over}/${m.overs_per_innings}`
              : (m.result_text ??
                (m.toss_winner
                  ? `${t.toss}: ${m.toss_winner} (${m.toss_decision ?? "bat"})`
                  : "Scheduled"));

            return (
              <article key={m.id} className={styles.card} onClick={() => onOpenMatch(m.id)}>
                <div className={styles.cardMeta}>
                  <StatusBadge status={m.status} />
                  <span className={styles.fmtChip}>{m.format ?? "T20"}</span>
                  <DataSourceBadge source={m.data_source} compact />
                  {isFavTeam && (
                    <Star size={12} className={styles.favStar} aria-label="Favorite team match" />
                  )}
                </div>

                <h2 className={styles.matchName}>{m.name}</h2>

                <div className={styles.scores}>
                  {(m.innings_scores?.length ?? 0) > 0 ? (
                    m.innings_scores!.map((inn) => (
                      <div key={inn.innings_number} className={styles.teamRow}>
                        <div className={styles.teamLeft}>
                          <TeamBadge teamName={inn.batting_team} size="sm" />
                          <span className={styles.teamName}>
                            {inn.batting_team}
                            {(m.format === "TEST" || m.format === "FIRST_CLASS") && (
                              <span className={styles.innTag}> I{inn.innings_number}</span>
                            )}
                          </span>
                        </div>
                        <span className={styles.scoreVal}>
                          {inn.runs}/{inn.wickets}
                          {inn.is_declared ? "d" : ""}
                          <span className={styles.oversVal}> ({inn.overs})</span>
                        </span>
                      </div>
                    ))
                  ) : (
                    <>
                      <div className={styles.teamRow}>
                        <div className={styles.teamLeft}>
                          <TeamBadge teamName={m.batting_team} size="sm" />
                          <span className={styles.teamName}>{m.batting_team}</span>
                        </div>
                        <span className={styles.scoreVal}>
                          {isLive || m.score.legal_balls > 0
                            ? `${m.score.runs}/${m.score.wickets}`
                            : "—"}
                          {(isLive || m.score.legal_balls > 0) && (
                            <span className={styles.oversVal}> ({m.score.overs})</span>
                          )}
                        </span>
                      </div>
                      <div className={styles.teamRow}>
                        <div className={styles.teamLeft}>
                          <TeamBadge teamName={m.bowling_team} size="sm" />
                          <span className={styles.teamMuted}>{m.bowling_team}</span>
                        </div>
                        <span className={styles.yetToBat}>{isLive ? "Yet to bat" : "—"}</span>
                      </div>
                    </>
                  )}
                </div>

                {m.venue && (
                  <p className={styles.venue}>
                    <MapPin size={12} aria-hidden="true" />
                    <span>{m.venue}</span>
                  </p>
                )}

                <div className={styles.footer}>
                  <span className={`${styles.statusCopy} ${isLive ? styles.statusCopyLive : ""}`}>
                    {statusNote}
                  </span>
                  <button
                    type="button"
                    className={styles.openLink}
                    aria-label={`Open Match Centre for ${m.name}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      onOpenMatch(m.id);
                    }}
                  >
                    <span>Open Match Centre</span>
                    <ArrowRight size={13} aria-hidden="true" />
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Tournament Highlights Rail */}
      {tournaments.length > 0 && (
        <section className={styles.subSection} aria-label="Tournament highlights">
          <div className={styles.subHead}>
            <h2>
              <Trophy size={16} aria-hidden="true" /> Competitions &amp; Series
            </h2>
            {onNavigate && (
              <button
                type="button"
                className={styles.viewAllBtn}
                onClick={() => onNavigate("tournaments")}
              >
                Tournament Centre <ArrowRight size={13} aria-hidden="true" />
              </button>
            )}
          </div>
          <div className={styles.tourneyGrid}>
            {tournaments.map((tr) => (
              <button
                key={tr.id}
                type="button"
                className={styles.tourneyCard}
                onClick={() => onNavigate?.("tournaments")}
              >
                <div className={styles.cardMeta}>
                  <span className={styles.fmtChip}>{tr.format}</span>
                  <DataSourceBadge source={tr.data_source} compact />
                </div>
                <strong>{tr.name}</strong>
                <span className={styles.venue}>
                  {tr.team_count} teams · {tr.match_count} matches
                  {tr.leader ? ` · Leader: ${tr.leader}` : ""}
                </span>
              </button>
            ))}
          </div>
        </section>
      )}
    </section>
  );
}
