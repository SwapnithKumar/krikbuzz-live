export interface TeamMeta {
  code: string;
  color: string;
  textColor: string;
}

const TEAM_MAP: Record<string, TeamMeta> = {
  "india xi": { code: "IND", color: "#0066cc", textColor: "#ffffff" },
  "australia xi": { code: "AUS", color: "#eab308", textColor: "#111827" },
  "england xi": { code: "ENG", color: "#dc2626", textColor: "#ffffff" },
  "south africa xi": { code: "SA", color: "#15803d", textColor: "#ffffff" },
  "new zealand xi": { code: "NZ", color: "#1f2937", textColor: "#ffffff" },
  "pakistan xi": { code: "PAK", color: "#047857", textColor: "#ffffff" },
};

export function getTeamMeta(teamName: string): TeamMeta {
  const key = teamName.trim().toLowerCase();
  if (TEAM_MAP[key]) return TEAM_MAP[key];
  const words = teamName.trim().split(/\s+/);
  const code = (words[0]?.slice(0, 3) ?? "TM").toUpperCase();
  return { code, color: "#475569", textColor: "#ffffff" };
}
