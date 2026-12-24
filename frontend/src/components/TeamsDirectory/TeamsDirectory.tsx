import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Shield, Star } from "lucide-react";
import { api } from "../../services/api";
import { DataSourceBadge, StatusBadge, TeamBadge } from "../shared";
import styles from "./TeamsDirectory.module.css";

export interface TeamsDirectoryProps {
  favoriteTeams: string[];
  onToggleFavoriteTeam: (teamName: string) => void;
  onOpenMatch: (matchId: string) => void;
  onOpenPlayer: (playerId: string) => void;
}

export function TeamsDirectory({
  favoriteTeams,
  onToggleFavoriteTeam,
  onOpenMatch,
  onOpenPlayer,
}: TeamsDirectoryProps) {
  const [selectedTeamId, setSelectedTeamId] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ["teams"],
    queryFn: api.listTeams,
  });

  const detailQuery = useQuery({
    queryKey: ["team-detail", selectedTeamId],
    queryFn: () => api.getTeam(selectedTeamId!),
    enabled: Boolean(selectedTeamId),
  });

  if (selectedTeamId && detailQuery.isLoading) {
    return (
      <section className={styles.page} aria-label="Team profile">
        <button type="button" className={styles.backBtn} onClick={() => setSelectedTeamId(null)}>
          <ArrowLeft size={14} aria-hidden="true" /> All Teams
        </button>
        <p>Loading team profile…</p>
      </section>
    );
  }

  if (selectedTeamId && detailQuery.isError) {
    return (
      <section className={styles.page} aria-label="Team profile">
        <button type="button" className={styles.backBtn} onClick={() => setSelectedTeamId(null)}>
          <ArrowLeft size={14} aria-hidden="true" /> All Teams
        </button>
        <p role="alert">Unable to load team profile right now.</p>
      </section>
    );
  }

  if (selectedTeamId && detailQuery.data) {
    const t = detailQuery.data;
    const isFav = favoriteTeams.includes(t.name);
    return (
      <section className={styles.page} aria-label="Team profile">
        <button type="button" className={styles.backBtn} onClick={() => setSelectedTeamId(null)}>
          <ArrowLeft size={14} aria-hidden="true" /> All Teams
        </button>

        <header className={styles.hero} style={{ borderLeftColor: t.color }}>
          <div className={styles.heroLeft}>
            <TeamBadge teamName={t.name} />
            <div>
              <div className={styles.heroMeta}>
                <span className={styles.pill}>{t.category}</span>
                {t.region && <span className={styles.pill}>{t.region}</span>}
                <DataSourceBadge source={t.data_source} compact />
              </div>
              <h1 className={styles.title}>{t.name}</h1>
            </div>
          </div>
          <button
            type="button"
            className={`${styles.favBtn} ${isFav ? styles.favActive : ""}`}
            onClick={() => onToggleFavoriteTeam(t.name)}
          >
            <Star size={14} aria-hidden="true" />
            <span>{isFav ? "Following" : "Follow Team"}</span>
          </button>
        </header>

        <div className={styles.detailGrid}>
          <div className={styles.panel}>
            <h2>Squad ({t.squad.length})</h2>
            <div className={styles.squadGrid}>
              {t.squad.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  className={styles.playerCard}
                  onClick={() => onOpenPlayer(p.id)}
                >
                  <div className={styles.pTop}>
                    <strong>
                      {p.name}
                      {p.is_captain && <span className={styles.cap}>C</span>}
                    </strong>
                    {p.jersey_number !== null && <span className={styles.jersey}>#{p.jersey_number}</span>}
                  </div>
                  <span className={styles.role}>{p.role.replace("_", " ")}</span>
                  <span className={styles.style}>
                    {p.batting_style ?? ""}
                    {p.bowling_style ? ` · ${p.bowling_style}` : ""}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <aside className={styles.stack}>
            {t.head_to_head.length > 0 && (
              <div className={styles.panel}>
                <h2>Head-to-Head</h2>
                <div className={styles.h2hList}>
                  {t.head_to_head.map((h) => (
                    <div key={h.opponent} className={styles.h2hRow}>
                      <span>vs {h.opponent}</span>
                      <strong>
                        {h.wins}W · {h.losses}L ({h.matches}m)
                      </strong>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className={styles.panel}>
              <h2>Matches</h2>
              <div className={styles.matchList}>
                {t.matches.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    className={styles.matchBtn}
                    onClick={() => onOpenMatch(m.id)}
                  >
                    <div className={styles.pTop}>
                      <StatusBadge status={m.status} />
                      <span className={styles.pill}>{m.format}</span>
                    </div>
                    <strong>{m.name}</strong>
                    <span className={styles.style}>{m.result_text ?? m.venue}</span>
                  </button>
                ))}
              </div>
            </div>
          </aside>
        </div>
      </section>
    );
  }

  return (
    <section className={styles.page} aria-label="Teams directory">
      <div>
        <h1 className={styles.title}>
          <Shield size={22} aria-hidden="true" /> Teams
        </h1>
        <p className={styles.sub}>Explore squads, recent form, head-to-head records, and follow your favorite sides.</p>
      </div>

      <div className={styles.grid}>
        {(listQuery.data?.teams ?? []).map((tm) => {
          const isFav = favoriteTeams.includes(tm.name);
          return (
            <article key={tm.id} className={styles.card} onClick={() => setSelectedTeamId(tm.id)}>
              <div className={styles.cardTop}>
                <TeamBadge teamName={tm.name} />
                <button
                  type="button"
                  className={`${styles.starIcon} ${isFav ? styles.starActive : ""}`}
                  aria-label={`${isFav ? "Unfollow" : "Follow"} ${tm.name}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    onToggleFavoriteTeam(tm.name);
                  }}
                >
                  <Star size={14} />
                </button>
              </div>
              <h2>{tm.name}</h2>
              <div className={styles.heroMeta}>
                <span className={styles.pill}>{tm.category}</span>
                <span className={styles.pill}>{tm.squad_size} players</span>
              </div>
              <p className={styles.statLine}>
                {tm.matches_played > 0
                  ? `${tm.matches_won} won from ${tm.matches_played} tracked matches`
                  : "Showcase squad ready"}
              </p>
            </article>
          );
        })}
      </div>
    </section>
  );
}
