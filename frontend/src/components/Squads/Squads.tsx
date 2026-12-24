import { Avatar } from "../shared";
import type { PlayerInfo } from "../../types";
import styles from "./Squads.module.css";

export interface SquadsProps {
  players: PlayerInfo[];
  loading?: boolean;
}

const ROLE_LABEL: Record<string, string> = {
  batter: "BAT",
  bowler: "BOWL",
  all_rounder: "AR",
  wicket_keeper: "WK",
};

export function Squads({ players, loading = false }: SquadsProps) {
  if (loading) return <div className={styles.empty}>Loading squads…</div>;
  if (players.length === 0) return <div className={styles.empty}>No squad data available.</div>;

  const grouped = players.reduce<Record<string, PlayerInfo[]>>((acc, p) => {
    (acc[p.team] ??= []).push(p);
    return acc;
  }, {});

  return (
    <section className={styles.grid} aria-label="Playing squads">
      {Object.entries(grouped).map(([team, roster]) => (
        <div key={team} className={styles.teamCard}>
          <h3 className={styles.teamTitle}>
            <span>{team}</span>
            <span className={styles.count}>{roster.length}</span>
          </h3>
          <ul className={styles.list}>
            {roster.map((p) => (
              <li key={p.id} className={styles.player}>
                <Avatar name={p.short_name} src={p.avatar_url} size="md" />
                <div className={styles.info}>
                  <span className={styles.name}>{p.name}</span>
                  <span className={styles.meta}>
                    #{p.jersey_number ?? "-"} · {p.short_name}
                  </span>
                </div>
                <span className={styles.role}>{ROLE_LABEL[p.role] ?? p.role}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
