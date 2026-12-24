import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Calendar, Trophy } from "lucide-react";
import { api } from "../../services/api";
import { DataSourceBadge, StatusBadge, TeamBadge } from "../shared";
import styles from "./TournamentCentre.module.css";

export interface TournamentCentreProps {
  onOpenMatch: (matchId: string) => void;
}

export function TournamentCentre({ onOpenMatch }: TournamentCentreProps) {
  const [selectedId, setSelectedId] = useState<string>("");

  const listQuery = useQuery({
    queryKey: ["tournaments"],
    queryFn: api.listTournaments,
  });

  const tournaments = listQuery.data?.tournaments ?? [];
  const activeId = selectedId || tournaments[0]?.id || "";

  useEffect(() => {
    if (!selectedId && tournaments[0]?.id) {
      setSelectedId(tournaments[0].id);
    }
  }, [selectedId, tournaments]);

  const detailQuery = useQuery({
    queryKey: ["tournament-detail", activeId],
    queryFn: () => api.getTournament(activeId),
    enabled: Boolean(activeId),
  });

  const detail = detailQuery.data;

  return (
    <section className={styles.page} aria-label="Tournament centre">
      <div className={styles.heading}>
        <div>
          <h1 className={styles.title}>
            <Trophy size={22} aria-hidden="true" /> Tournament Centre
          </h1>
          <p className={styles.sub}>
            Multi-format series, points tables, net run rate (NRR), fixtures, and qualification scenarios.
          </p>
        </div>
      </div>

      {listQuery.isLoading && <p className={styles.sub}>Loading tournaments…</p>}
      {listQuery.isError && (
        <p className={styles.sub} role="alert">
          Unable to load tournaments right now.
        </p>
      )}

      <div className={styles.selector}>
        {tournaments.map((t) => (
          <button
            key={t.id}
            type="button"
            className={`${styles.compCard} ${activeId === t.id ? styles.compActive : ""}`}
            onClick={() => setSelectedId(t.id)}
          >
            <div className={styles.compTop}>
              <span className={styles.fmtPill}>{t.format}</span>
              <DataSourceBadge source={t.data_source} compact />
            </div>
            <strong>{t.name}</strong>
            <span className={styles.compMeta}>
              {t.season} · {t.team_count} teams · {t.match_count} matches
            </span>
          </button>
        ))}
      </div>

      {detailQuery.isLoading ? (
        <div className={styles.empty}>Loading tournament table…</div>
      ) : detail ? (
        <div className={styles.grid}>
          <div className={styles.panel}>
            <div className={styles.panelHead}>
              <div>
                <h2>{detail.name} — Standings</h2>
                {detail.description && <p className={styles.desc}>{detail.description}</p>}
              </div>
              <DataSourceBadge source={detail.data_source} />
            </div>

            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Team</th>
                    <th className={styles.num}>P</th>
                    <th className={styles.num}>W</th>
                    <th className={styles.num}>L</th>
                    <th className={styles.num}>NR</th>
                    <th className={styles.num}>Pts</th>
                    <th className={styles.num}>NRR</th>
                    <th>Form</th>
                    <th>Scenario</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.standings.map((row) => (
                    <tr key={row.team_name}>
                      <td className={styles.num}>{row.position}</td>
                      <td>
                        <span className={styles.teamCell}>
                          <TeamBadge teamName={row.team_name} size="sm" />
                          <strong>{row.team_name}</strong>
                        </span>
                      </td>
                      <td className={styles.num}>{row.played}</td>
                      <td className={styles.num}>{row.won}</td>
                      <td className={styles.num}>{row.lost}</td>
                      <td className={styles.num}>{row.no_result}</td>
                      <td className={`${styles.num} ${styles.pts}`}>{row.points}</td>
                      <td className={styles.num}>
                        {row.net_run_rate > 0 ? `+${row.net_run_rate.toFixed(3)}` : row.net_run_rate.toFixed(3)}
                      </td>
                      <td>
                        <div className={styles.formRow}>
                          {row.form_last5.map((f, idx) => (
                            <span
                              key={idx}
                              className={`${styles.formDot} ${
                                f === "W" ? styles.formW : f === "L" ? styles.formL : styles.formN
                              }`}
                            >
                              {f}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className={styles.scenario}>{row.qualification_status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {detail.playoff_structure && Object.keys(detail.playoff_structure).length > 0 && (
              <div className={styles.bracket}>
                <h3>Series &amp; Playoff Format</h3>
                <div className={styles.bracketGrid}>
                  {Object.entries(detail.playoff_structure).map(([k, v]) => (
                    <div key={k} className={styles.bracketItem}>
                      <span className={styles.bracketKey}>{k.replace("_", " ")}</span>
                      <strong>{String(v)}</strong>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <aside className={styles.panel}>
            <div className={styles.panelHead}>
              <h2>
                <Calendar size={16} aria-hidden="true" /> Fixtures &amp; Results
              </h2>
            </div>
            <div className={styles.matchList}>
              {detail.matches.length === 0 ? (
                <p className={styles.empty}>No matches scheduled yet in this series.</p>
              ) : (
                detail.matches.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    className={styles.matchCard}
                    onClick={() => onOpenMatch(m.id)}
                  >
                    <div className={styles.matchTop}>
                      <StatusBadge status={m.status} />
                      <span className={styles.fmtPill}>{m.format}</span>
                    </div>
                    <strong>{m.name}</strong>
                    <span className={styles.matchVenue}>{m.venue}</span>
                    {m.result_text && <span className={styles.result}>{m.result_text}</span>}
                    <span className={styles.openCta}>
                      Open Match Centre <ArrowRight size={12} aria-hidden="true" />
                    </span>
                  </button>
                ))
              )}
            </div>
          </aside>
        </div>
      ) : null}
    </section>
  );
}
