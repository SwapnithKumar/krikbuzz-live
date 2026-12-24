import type {
  AskResponse,
  AuthResponse,
  BallEvent,
  ChatMessage,
  LeaderboardEntry,
  MarketPredictionRecord,
  MatchAnalyticsData,
  MatchInfo,
  PlayerInfo,
  PlayerProfile,
  PredictionBucket,
  PredictionMarket,
  PredictionRecord,
  ProviderStatus,
  ScorecardData,
  StrategistReport,
  TeamProfile,
  TeamSummary,
  TournamentDetail,
  TournamentSummary,
  User,
  UserPreferences,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
const WS_BASE = (import.meta.env.VITE_WS_BASE_URL ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let unauthorizedHandler: (() => void) | null = null;
export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

export function getWebSocketUrl(matchId: string, since?: number): string {
  const base =
    WS_BASE ||
    `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;
  const params = new URLSearchParams({ matchId });
  if (typeof since === "number" && since >= 0) {
    params.set("since", String(since));
  }
  return `${base}/ws?${params.toString()}`;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const body = await resp.json();
      if (typeof body?.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
        detail = String(body.detail[0].msg);
      }
    } catch {
      // ignore non-JSON errors
    }
    if (resp.status === 401 && token) {
      unauthorizedHandler?.();
    }
    throw new ApiError(resp.status, detail);
  }
  return (await resp.json()) as T;
}

export const api = {
  signup(payload: { name: string; email: string; password: string }) {
    return request<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  login(payload: { email: string; password: string }) {
    return request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  me(token: string) {
    return request<User>("/api/auth/me", {}, token);
  },
  listMatches() {
    return request<{ matches: MatchInfo[] }>("/api/matches");
  },
  getBalls(matchId: string, since = 0) {
    return request<{ balls: BallEvent[]; last_seq: number }>(
      `/api/matches/${encodeURIComponent(matchId)}/balls?since=${since}`,
    );
  },
  getChat(matchId: string) {
    return request<{ match_id: string; messages: ChatMessage[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/chat`,
    );
  },
  postChat(matchId: string, text: string, token: string) {
    return request<ChatMessage>(
      `/api/matches/${encodeURIComponent(matchId)}/chat`,
      { method: "POST", body: JSON.stringify({ text }) },
      token,
    );
  },
  submitPrediction(
    matchId: string,
    payload: { innings: number; over: number; bucket: PredictionBucket },
    token: string,
  ) {
    return request<PredictionRecord>(
      `/api/matches/${encodeURIComponent(matchId)}/predictions`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    );
  },
  getMyPredictions(matchId: string, token: string) {
    return request<{
      match_id: string;
      total_points: number;
      exact_hits: number;
      predictions: PredictionRecord[];
    }>(`/api/matches/${encodeURIComponent(matchId)}/predictions/me`, {}, token);
  },
  getLeaderboard(matchId: string) {
    return request<{ match_id: string; leaderboard: LeaderboardEntry[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/leaderboard`,
    );
  },
  getScorecard(matchId: string) {
    return request<ScorecardData>(`/api/matches/${encodeURIComponent(matchId)}/scorecard`);
  },
  getCommentary(matchId: string) {
    return request<{
      match_id: string;
      commentary: Array<{ ball_seq: number; commentary: string; provider: string }>;
      innings_summaries: Array<{
        cycle: number;
        innings: number;
        batting_team: string;
        headline: string;
        highlights: string[];
        top_scorer_name?: string | null;
        top_scorer_runs?: number | null;
        top_scorer_balls?: number | null;
        top_bowler_name?: string | null;
        top_bowler_wickets?: number | null;
        top_bowler_runs?: number | null;
        player_of_innings_name?: string | null;
        hero_image_url?: string | null;
        provider: string;
        timestamp: string;
      }>;
    }>(`/api/matches/${encodeURIComponent(matchId)}/commentary`);
  },
  getPlayers(matchId: string) {
    return request<{ match_id: string; players: PlayerInfo[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/players`,
    );
  },
  askMatch(matchId: string, question: string, token: string, language = "en") {
    return request<AskResponse>(
      `/api/matches/${encodeURIComponent(matchId)}/ask`,
      { method: "POST", body: JSON.stringify({ question, language }) },
      token,
    );
  },
  simulate(matchId: string, token: string, count = 1) {
    return request<{ match_id: string; generated: number; balls: BallEvent[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/simulate`,
      { method: "POST", body: JSON.stringify({ count }) },
      token,
    );
  },
  getAnalytics(matchId: string) {
    return request<MatchAnalyticsData>(`/api/matches/${encodeURIComponent(matchId)}/analytics`);
  },
  getStrategist(matchId: string, language = "en") {
    return request<StrategistReport>(
      `/api/matches/${encodeURIComponent(matchId)}/strategist?language=${encodeURIComponent(language)}`,
    );
  },
  askStrategist(matchId: string, question: string, token: string, language = "en") {
    return request<StrategistReport>(
      `/api/matches/${encodeURIComponent(matchId)}/strategist`,
      { method: "POST", body: JSON.stringify({ question, language }) },
      token,
    );
  },
  listTournaments() {
    return request<{ tournaments: TournamentSummary[] }>("/api/tournaments");
  },
  getTournament(competitionId: string) {
    return request<TournamentDetail>(`/api/tournaments/${encodeURIComponent(competitionId)}`);
  },
  listTeams() {
    return request<{ teams: TeamSummary[] }>("/api/teams");
  },
  getTeam(teamId: string) {
    return request<TeamProfile>(`/api/teams/${encodeURIComponent(teamId)}`);
  },
  listAllPlayers(team?: string) {
    const q = team ? `?team=${encodeURIComponent(team)}` : "";
    return request<{ players: PlayerInfo[] }>(`/api/players${q}`);
  },
  getPlayer(playerId: string) {
    return request<PlayerProfile>(`/api/players/${encodeURIComponent(playerId)}`);
  },
  getProviders() {
    return request<{ providers: ProviderStatus[] }>("/api/providers/status");
  },
  getPredictionMarkets(matchId: string) {
    return request<{ match_id: string; disclaimer: string; markets: PredictionMarket[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/predictions/markets`,
    );
  },
  getMyMarketPredictions(matchId: string, token: string) {
    return request<{ match_id: string; predictions: MarketPredictionRecord[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/predictions/markets/me`,
      {},
      token,
    );
  },
  submitMarketPrediction(
    matchId: string,
    payload: { market_type: string; selection: string; innings?: number },
    token: string,
  ) {
    return request<MarketPredictionRecord>(
      `/api/matches/${encodeURIComponent(matchId)}/predictions/markets`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    );
  },
  getPreferences(token: string) {
    return request<UserPreferences>("/api/me/preferences", {}, token);
  },
  savePreferences(prefs: UserPreferences, token: string) {
    return request<UserPreferences>(
      "/api/me/preferences",
      { method: "PUT", body: JSON.stringify(prefs) },
      token,
    );
  },
};
