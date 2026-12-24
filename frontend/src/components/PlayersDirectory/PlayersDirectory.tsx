import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Info, Search, Star, Users } from "lucide-react";
import { api } from "../../services/api";
import { StatusBadge, TeamBadge } from "../shared";
import styles from "./PlayersDirectory.module.css";

export interface PlayersDirectoryProps {
  initialPlayerId?: string | null;
  favoritePlayers: string[];
  onToggleFavoritePlayer: (playerId: string) => void;
  onOpenMatch: (matchId: string) => void;
}

export function PlayersDirectory({
  initialPlayerId = null,
  favoritePlayers,
  onToggleFavoritePlayer,
  onOpenMatch,
}: PlayersDirectoryProps) {
  const [selectedId, setSelectedId] = useState<string | null>(initialPlayerId);
  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<string>("all");

  useEffect(() => {
    setSelectedId(initialPlayerId);
  }, [initialPlayerId]);

  const listQuery = useQuery({
    queryKey: ["players-all"],
    queryFn: () => api.listAllPlayers(),
  });

  const detailQuery = useQuery({
    queryKey: ["player-detail", selectedId],
    queryFn: () => api.getPlayer(selectedId!),
    enabled: Boolean(selectedId),
  });

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (listQuery.data?.players ?? []).filter((p) => {
      if (roleFilter !== "all" && p.role !== roleFilter) return false;
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        p.team.toLowerCase().includes(q) ||
        p.role.toLowerCase().includes(q)
      );
    });
  }, [listQuery.data, query, roleFilter]);

  if (selectedId && detailQuery.isLoading) {
    return (
      <section className={styles.page} aria-label="Player profile">
        <button type="button" className={styles.backBtn} onClick={() => setSelectedId(null)}>
          <ArrowLeft size={14} aria-hidden="true" /> All Players
        </button>
        <p>Loading player profile…</p>
      </section>
    );
  }

  if (selectedId && detailQuery.isError) {
    return (
      <section className={styles.page} aria-label="Player profile">
        <button type="button" className={styles.backBtn} onClick={() => setSelectedId(null)}>
          <ArrowLeft size={14} aria-hidden="true" /> All Players
        </button>
        <p role="alert">Unable to load player profile right now.</p>
      </section>
    );
  }

  if (selectedId && detailQuery.data) {
    const p = detailQuery.data;
    const isFav = favoritePlayers.includes(p.id);
    return (
      <section className={styles.page} aria-label="Player profile">
        <button type="button" className={styles.backBtn} onClick={() => setSelectedId(null)}>
          <ArrowLeft size={14} aria-hidden="true" /> All Players
        </button>

        <header className={styles.hero}>
          <div className={styles.heroLeft}>
            <TeamBadge teamName={p.team} />
            <div>
              <div className={styles.metaRow}>
                <span className={styles.pill}>{p.role.replace("_", " ")}</span>
                {p.jersey_number !== null && <span className={styles.pill}>#{p.jersey_number}</span>}
                {p.is_captain && <span className={styles.capPill}>Captain</span>}
              </div>
              <h1 className={styles.title}>{p.name}</h1>
              <p className={styles.sub}>
                {p.team}
                {p.batting_style ? ` · ${p.batting_style}` : ""}
                {p.bowling_style ? ` · ${p.bowling_style}` : ""}
              </p>
            </div>
          </div>

          <button
            type="button"
            className={`${styles.favBtn} ${isFav ? styles.favActive : ""}`}
            onClick={() => onToggleFavoritePlayer(p.id)}
          >
            <Star size={14} aria-hidden="true" />
            <span>{isFav ? "Following" : "Follow Player"}</span>
          </button>
        </header>

        <div className={styles.note}>
          <Info size={13} aria-hidden="true" />
          <span>{p.data_note}</span>
        </div>

        <div className={styles.kpiGrid}>
          <div className={styles.kpi}><span>Matches</span><strong>{p.totals.matches}</strong></div>
          <div className={styles.kpi}><span>Runs</span><strong>{p.totals.runs}</strong></div>
          <div className={styles.kpi}><span>Strike Rate</span><strong>{p.totals.strike_rate.toFixed(1)}</strong></div>
          <div className={styles.kpi}><span>Wickets</span><strong>{p.totals.wickets}</strong></div>
          <div className={styles.kpi}><span>Economy</span><strong>{p.totals.economy.toFixed(2)}</strong></div>
        </div>

        <div className={styles.panel}>
          <h2>Format-wise Statistics</h2>
          {p.format_stats.length === 0 ? (
            <p className={styles.sub}>No ball-by-ball records logged for this player yet.</p>
          ) : (
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>Format</th>
                    <th className={styles.num}>M</th>
                    <th className={styles.num}>Runs</th>
                    <th className={styles.num}>BF</th>
                    <th className={styles.num}>SR</th>
                    <th className={styles.num}>4s/6s</th>
                    <th className={styles.num}>Wkts</th>
                    <th className={styles.num}>Overs</th>
                    <th className={styles.num}>Econ</th>
                  </tr>
                </thead>
                <tbody>
                  {p.format_stats.map((fs) => (
                    <tr key={fs.format}>
                      <td><span className={styles.pill}>{fs.format}</span></td>
                      <td className={styles.num}>{fs.matches}</td>
                      <td className={styles.num}><strong>{fs.runs}</strong></td>
                      <td className={styles.num}>{fs.balls_faced}</td>
                      <td className={styles.num}>{fs.strike_rate.toFixed(1)}</td>
                      <td className={styles.num}>{fs.fours}/{fs.sixes}</td>
                      <td className={styles.num}><strong>{fs.wickets}</strong></td>
                      <td className={styles.num}>{fs.overs_bowled}</td>
                      <td className={styles.num}>{fs.economy.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {p.recent_matches.length > 0 && (
          <div className={styles.panel}>
            <h2>Recent Tracked Matches</h2>
            <div className={styles.grid}>
              {p.recent_matches.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  className={styles.card}
                  onClick={() => onOpenMatch(m.id)}
                >
                  <div className={styles.metaRow}>
                    <StatusBadge status={m.status} />
                    <span className={styles.pill}>{m.format}</span>
                  </div>
                  <strong>{m.name}</strong>
                  <span className={styles.sub}>{m.venue}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </section>
    );
  }

  return (
    <section className={styles.page} aria-label="Players directory">
      <div>
        <h1 className={styles.title}>
          <Users size={22} aria-hidden="true" /> Players
        </h1>
        <p className={styles.sub}>Browse squads, filter by role, and view statistics computed strictly from tracked match records.</p>
      </div>

      <div className={styles.toolbar}>
        <div className={styles.roleTabs}>
          {[
            ["all", "All"],
            ["batter", "Batters"],
            ["bowler", "Bowlers"],
            ["all_rounder", "All-Rounders"],
            ["wicket_keeper", "Keepers"],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`${styles.roleTab} ${roleFilter === key ? styles.roleTabActive : ""}`}
              onClick={() => setRoleFilter(key)}
            >
              {label}
            </button>
          ))}
        </div>

        <label className={styles.searchWrap}>
          <Search size={14} aria-hidden="true" />
          <input
            type="search"
            className={styles.searchInput}
            placeholder="Search player or team…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
      </div>

      <div className={styles.grid}>
        {filtered.map((p) => {
          const isFav = favoritePlayers.includes(p.id);
          return (
            <article key={p.id} className={styles.card} onClick={() => setSelectedId(p.id)}>
              <div className={styles.cardTop}>
                <TeamBadge teamName={p.team} size="sm" />
                <button
                  type="button"
                  className={`${styles.starIcon} ${isFav ? styles.starActive : ""}`}
                  aria-label={`${isFav ? "Unfollow" : "Follow"} ${p.name}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    onToggleFavoritePlayer(p.id);
                  }}
                >
                  <Star size={14} />
                </button>
              </div>
              <strong>{p.name}</strong>
              <span className={styles.sub}>
                {p.team} · {p.role.replace("_", " ")}
              </span>
            </article>
          );
        })}
      </div>
    </section>
  );
}
