export interface User {
  id: string;
  name: string;
  email: string;
  role: "fan" | "admin";
  avatar_url?: string | null;
}

export interface PlayerInfo {
  id: string;
  name: string;
  short_name: string;
  team: string;
  role: string;
  jersey_number: number | null;
  avatar_url: string | null;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface ScoreSummary {
  runs: number;
  wickets: number;
  overs: string;
  legal_balls: number;
  run_rate: number;
  target: number | null;
  runs_required: number | null;
  required_run_rate: number | null;
  balls_remaining?: number | null;
}

export interface InningsScoreEntry {
  innings_number: number;
  innings_type?: string;
  batting_team: string;
  bowling_team: string;
  runs: number;
  wickets: number;
  overs: string;
  legal_balls: number;
  run_rate: number;
  target: number | null;
  is_declared?: boolean;
  is_forfeited?: boolean;
  is_follow_on?: boolean;
  status: string;
}

export interface PreviousOverSummary {
  over: number;
  runs: number;
  wickets: number;
  bowler: string;
  balls: string[];
}

export interface MatchInfo {
  id: string;
  name: string;
  competition_id?: string | null;
  series_name?: string;
  match_number?: string | null;
  match_date?: string | null;
  venue?: string;
  format?: string;
  category?: string;
  data_source?: "live_feed" | "demo_simulation" | "historical" | string;
  balls_per_over?: number;
  max_legal_balls?: number | null;
  max_days?: number;
  current_day?: number;
  current_session?: number;
  follow_on_enforced?: boolean;
  dls_applied?: boolean;
  revised_target?: number | null;
  revised_overs?: number | null;
  super_over_count?: number;
  weather_note?: string | null;
  lead_deficit_text?: string | null;
  team_a: string;
  team_b: string;
  toss_winner?: string | null;
  toss_decision?: string | null;
  winner_team?: string | null;
  result_type?: string | null;
  result_text?: string | null;
  player_of_match_id?: string | null;
  player_of_match_name?: string | null;
  batting_team: string;
  bowling_team: string;
  status: string;
  current_innings: number;
  current_cycle: number;
  overs_per_innings: number;
  current_over: number;
  next_predictable_over: number;
  last_seq: number;
  score: ScoreSummary;
  innings_scores?: InningsScoreEntry[];
  previous_over_summary: PreviousOverSummary | null;
  updated_at: string;
}

export interface BallEvent {
  type: "ball";
  id: string;
  seq: number;
  match_id: string;
  cycle: number;
  innings: number;
  over: number;
  ball: number;
  runs: number;
  batter_runs: number;
  extras: number;
  extra_type: string | null;
  total_runs: number;
  is_legal: boolean;
  wicket: boolean;
  wicket_type: string | null;
  dismissed_batter_id?: string | null;
  dismissed_batter: string | null;
  striker_id?: string | null;
  striker: string;
  non_striker_id?: string | null;
  non_striker: string;
  bowler_id?: string | null;
  bowler: string;
  event_tag?: string;
  image_url?: string | null;
  commentary: string | null;
  commentary_provider: string | null;
  score: ScoreSummary;
  timestamp: string;
}

export interface CommentaryEvent {
  type: "commentary";
  match_id: string;
  ball_id: string;
  ball_seq: number;
  over: number;
  ball: number;
  commentary: string;
  provider: string;
  timestamp: string;
}

export interface InningsSummaryEvent {
  type: "innings_summary";
  match_id: string;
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
}

export interface ChatMessage {
  type: "chat";
  id: string;
  match_id: string;
  user_id: string;
  user_name: string;
  user_avatar_url?: string | null;
  text: string;
  moderation_status: string;
  timestamp: string;
}

export type PredictionBucket = "0-5" | "6-10" | "11+";

export interface PredictionRecord {
  id: string;
  user_id: string;
  match_id: string;
  cycle: number;
  innings: number;
  over: number;
  bucket: PredictionBucket;
  actual_runs: number | null;
  actual_bucket: PredictionBucket | null;
  points: number | null;
  status: "pending" | "scored";
  created_at: string;
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  username: string;
  total_points: number;
  correct_predictions: number;
  total_predictions: number;
  accuracy_pct: number;
}

export interface AskResponse {
  answer: string;
  intent: string;
  grounded: boolean;
  provider: string;
  data_snapshot: Record<string, unknown> | null;
  generated_sql?: string | null;
}

export interface BattingStatRow {
  name: string;
  runs: number;
  balls: number;
  fours: number;
  sixes: number;
  strike_rate: number;
  dismissed: boolean;
  wicket_type: string | null;
  dismissal_text?: string | null;
}

export interface BowlingStatRow {
  name: string;
  legal_balls: number;
  overs: string;
  runs_conceded: number;
  wickets: number;
  maidens?: number;
  dots?: number;
  wides: number;
  no_balls: number;
  economy: number;
}

export interface FallOfWicketRow {
  wicket_number: number;
  batter: string;
  score: number;
  overs: string;
  wicket_type: string | null;
  dismissal_text?: string | null;
  bowler: string;
}

export interface OverSeriesEntry {
  over: number;
  runs: number;
  wickets: number;
  bowler: string;
  balls: string[];
  cumulative_runs: number;
}

export interface PartnershipInfo {
  runs: number;
  balls: number;
  extras: number;
  batters: { name: string; runs: number; balls: number }[];
}

export interface WinProbabilityInfo {
  batting_team: string;
  batting_pct: number;
  bowling_team: string;
  bowling_pct: number;
  draw_pct?: number;
  model?: string;
  is_estimate?: boolean;
}

export interface InningsScorecard {
  innings_number: number;
  innings_type?: string;
  batting_team: string;
  bowling_team: string;
  status: string;
  is_declared?: boolean;
  is_forfeited?: boolean;
  is_follow_on?: boolean;
  total_runs: number;
  wickets: number;
  legal_balls: number;
  overs: string;
  run_rate: number;
  target: number | null;
  runs_required: number | null;
  required_run_rate: number | null;
  projected_score?: number | null;
  win_probability?: WinProbabilityInfo;
  dot_balls?: number;
  fours: number;
  sixes: number;
  extras: { wide: number; no_ball: number; bye: number; leg_bye: number; total: number };
  powerplay?: { runs: number; wickets: number; overs: string } | null;
  did_not_bat?: string[];
  partnership?: PartnershipInfo | null;
  overs_series?: OverSeriesEntry[];
  batting: BattingStatRow[];
  bowling: BowlingStatRow[];
  fall_of_wickets: FallOfWicketRow[];
  summary?: {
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
    provider?: string;
  } | null;
}

export interface ScorecardData {
  match_id: string;
  name: string;
  cycle: number;
  status: string;
  current_innings: number;
  last_seq: number;
  innings: InningsScorecard[];
}

export type WsConnectionState = "connecting" | "live" | "reconnecting" | "offline";

export interface TournamentSummary {
  id: string;
  name: string;
  short_name: string;
  season: string;
  format: string;
  category: string;
  status: string;
  data_source: string;
  description?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  match_count: number;
  team_count: number;
  leader?: string | null;
}

export interface TournamentStandingRow {
  position: number;
  group_name: string;
  team_name: string;
  played: number;
  won: number;
  lost: number;
  tied: number;
  drawn: number;
  no_result: number;
  points: number;
  net_run_rate: number;
  form_last5: string[];
  qualification_status: string;
}

export interface TournamentDetail {
  id: string;
  name: string;
  short_name: string;
  season: string;
  format: string;
  category: string;
  status: string;
  data_source: string;
  description?: string | null;
  playoff_structure?: Record<string, string>;
  standings: TournamentStandingRow[];
  matches: Array<{
    id: string;
    name: string;
    match_number?: string | null;
    venue: string;
    format: string;
    team_a: string;
    team_b: string;
    status: string;
    result_text?: string | null;
    data_source: string;
  }>;
}

export interface TeamSummary {
  id: string;
  name: string;
  short_name: string;
  code: string;
  color: string;
  category: string;
  region?: string | null;
  data_source: string;
  squad_size: number;
  matches_played: number;
  matches_won: number;
}

export interface TeamProfile {
  id: string;
  name: string;
  short_name: string;
  code: string;
  color: string;
  category: string;
  region?: string | null;
  data_source: string;
  squad: Array<{
    id: string;
    name: string;
    short_name: string;
    role: string;
    jersey_number: number | null;
    batting_style?: string | null;
    bowling_style?: string | null;
    is_captain?: boolean;
  }>;
  standings: Array<{
    competition_id: string;
    played: number;
    won: number;
    lost: number;
    points: number;
    net_run_rate: number;
    form_last5: string[];
  }>;
  matches: Array<{
    id: string;
    name: string;
    format: string;
    status: string;
    venue: string;
    result_text?: string | null;
    data_source: string;
  }>;
  head_to_head: Array<{ opponent: string; matches: number; wins: number; losses: number }>;
}

export interface PlayerProfile {
  id: string;
  name: string;
  short_name: string;
  team: string;
  role: string;
  jersey_number: number | null;
  batting_style?: string | null;
  bowling_style?: string | null;
  is_captain?: boolean;
  data_note: string;
  totals: {
    matches: number;
    runs: number;
    balls_faced: number;
    strike_rate: number;
    wickets: number;
    overs_bowled: string;
    economy: number;
  };
  format_stats: Array<{
    format: string;
    matches: number;
    runs: number;
    balls_faced: number;
    strike_rate: number;
    fours: number;
    sixes: number;
    wickets: number;
    overs_bowled: string;
    economy: number;
  }>;
  recent_matches: Array<{
    id: string;
    name: string;
    format: string;
    status: string;
    venue: string;
    data_source: string;
  }>;
}

export interface MatchAnalyticsData {
  match_id: string;
  format: string;
  data_source: string;
  spatial_telemetry_mode: "simulated_estimate" | "tracked";
  turning_points: Array<{
    kind: string;
    innings: number;
    over_ball: string;
    title: string;
    detail: string;
    impact_score: number;
  }>;
  innings: Array<{
    innings_number: number;
    batting_team: string;
    bowling_team: string;
    batters: Array<{
      name: string;
      runs: number;
      balls: number;
      dots: number;
      fours: number;
      sixes: number;
      strike_rate: number;
      dot_pct: number;
      boundary_pct: number;
      phase_runs: Record<string, number>;
    }>;
    bowlers: Array<{
      name: string;
      overs: string;
      runs_conceded: number;
      wickets: number;
      economy: number;
      bowling_sr: number | null;
      dot_pct: number;
      boundary_pct: number;
    }>;
    phases: Array<{
      phase: string;
      overs: string;
      runs: number;
      wickets: number;
      run_rate: number;
      fours: number;
      sixes: number;
      dots: number;
    }>;
    matchups: Array<{
      batter: string;
      bowler: string;
      runs: number;
      balls: number;
      dismissals: number;
      strike_rate: number;
    }>;
    partnerships: Array<{
      wicket: number;
      runs: number;
      balls: number;
      unbroken?: boolean;
      batters: Array<{ name: string; runs: number; balls: number }>;
    }>;
    wagon_wheel: Array<{
      seq: number;
      over_ball: string;
      batter: string;
      bowler: string;
      runs: number;
      zone: string;
      angle: number;
      distance: number;
    }>;
    wagon_zones: Record<string, number>;
    pitch_map: Array<{
      seq: number;
      over_ball: string;
      bowler: string;
      batter: string;
      line: string;
      length: string;
      runs: number;
      wicket: boolean;
    }>;
  }>;
}

export interface StrategistReport {
  match_id: string;
  format: string;
  data_source: string;
  provider: string;
  headline: string;
  direct_answer?: string | null;
  verified_stats: string[];
  calculated_insights: string[];
  model_estimates: string[];
  tactical_suggestions: string[];
  disclaimer: string;
}

export interface PredictionMarket {
  market_type: string;
  title: string;
  points: number;
  locked: boolean;
  options: string[];
}

export interface MarketPredictionRecord {
  id: string;
  market_type: string;
  selection: string;
  innings: number;
  status: string;
  points?: number | null;
  actual_outcome?: string | null;
  created_at: string;
}

export interface UserPreferences {
  favorite_teams: string[];
  favorite_players: string[];
  followed_matches: string[];
  match_reminders: string[];
  notify_wickets: boolean;
  notify_milestones: boolean;
  notify_toss: boolean;
  notify_match_start: boolean;
}

export interface ProviderStatus {
  id: string;
  display_name: string;
  mode: string;
  status: string;
  enabled: boolean;
  note: string;
  records_synced: number;
  last_sync_at?: string | null;
}
