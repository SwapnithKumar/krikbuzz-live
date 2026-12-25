import { useCallback, useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BarChart3,
  ClipboardList,
  Info,
  LogIn,
  LogOut,
  MessageSquare,
  Moon,
  Radio,
  Shield,
  Sparkles,
  Sun,
  Target,
  TrendingUp,
  Users,
} from "lucide-react";
import { AIStrategist } from "../components/AIStrategist";
import { AnalyticsPanel } from "../components/AnalyticsPanel";
import { AskMatch } from "../components/AskMatch";
import { AuthModal } from "../components/AuthModal";
import { BallFeed } from "../components/BallFeed";
import { FanChat } from "../components/FanChat";
import { FavoritesDashboard } from "../components/FavoritesDashboard";
import { Leaderboard } from "../components/Leaderboard";
import { MarketPredictions } from "../components/MarketPredictions";
import { MatchCharts } from "../components/MatchCharts";
import { MatchInfoTab } from "../components/MatchInfoTab";
import { MatchesHome } from "../components/MatchesHome";
import { MatchesStrip } from "../components/MatchesStrip";
import { PlayersDirectory } from "../components/PlayersDirectory";
import { Prediction } from "../components/Prediction";
import { Scoreboard } from "../components/Scoreboard";
import { Scorecard } from "../components/Scorecard";
import { Squads } from "../components/Squads";
import { TeamsDirectory } from "../components/TeamsDirectory";
import { TournamentCentre } from "../components/TournamentCentre";
import { useAuth } from "../features/auth/AuthContext";
import { usePreferences } from "../features/prefs/PreferencesContext";
import { useMatchStream } from "../hooks/useMatchStream";
import { api } from "../services/api";
import {
  loadOfflineScorecard,
  loadOfflineSnapshot,
  notifyWicket,
  saveOfflineScorecard,
  saveOfflineSnapshot,
} from "../services/offline";
import type {
  BallEvent,
  ChatMessage,
  CommentaryEvent,
  InningsSummaryEvent,
  MatchInfo,
  UserPreferences,
} from "../types";
import styles from "./App.module.css";

type PlatformView = "home" | "tournaments" | "teams" | "players" | "favorites";
type MatchSection = keyof typeof SECTION_ICONS;

const SECTION_ICONS = {
  commentary: Radio,
  scorecard: ClipboardList,
  analytics: BarChart3,
  graphs: TrendingUp,
  squads: Users,
  info: Info,
  predict: Target,
  ask: Sparkles,
  chat: MessageSquare,
} as const;

const DEFAULT_PREFS: UserPreferences = {
  favorite_teams: [],
  favorite_players: [],
  followed_matches: [],
  match_reminders: [],
  notify_wickets: true,
  notify_milestones: true,
  notify_toss: false,
  notify_match_start: true,
};

function loadLocalPrefs(): UserPreferences {
  try {
    const raw = localStorage.getItem("krikbuzz_prefs");
    if (raw) return { ...DEFAULT_PREFS, ...JSON.parse(raw) };
  } catch {
    // ignore storage errors
  }
  return DEFAULT_PREFS;
}

function getRouteFromPath(): { view: PlatformView; matchId: string | null } {
  const path = window.location.pathname;
  const m = path.match(/^\/match\/([^/]+)$/);
  if (m) return { view: "home", matchId: decodeURIComponent(m[1]) };
  if (path === "/tournaments") return { view: "tournaments", matchId: null };
  if (path === "/teams") return { view: "teams", matchId: null };
  if (path === "/players") return { view: "players", matchId: null };
  if (path === "/favorites") return { view: "favorites", matchId: null };
  return { view: "home", matchId: null };
}

export function App() {
  const { user, token, logout } = useAuth();
  const { theme, setPreference, language, t } = usePreferences();
  const queryClient = useQueryClient();

  const initialRoute = getRouteFromPath();
  const [activeView, setActiveView] = useState<PlatformView>(initialRoute.view);
  const [selectedMatchId, setSelectedMatchId] = useState<string | null>(initialRoute.matchId);
  const [focusedPlayerId, setFocusedPlayerId] = useState<string | null>(null);
  const [briefingOpen, setBriefingOpen] = useState(false);
  const [section, setSection] = useState<MatchSection>("commentary");
  const [authOpen, setAuthOpen] = useState(false);
  const [prefs, setPrefs] = useState<UserPreferences>(loadLocalPrefs);

  const [match, setMatch] = useState<MatchInfo | null>(null);
  const [balls, setBalls] = useState<BallEvent[]>([]);
  const [commentaryBySeq, setCommentaryBySeq] = useState<
    Record<number, { text: string; provider: string }>
  >({});
  const [inningsSummary, setInningsSummary] = useState<InningsSummaryEvent | null>(null);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [isOfflineCache, setIsOfflineCache] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [toast, setToast] = useState<{ text: string } | null>(null);
  const announce = useCallback((text: string) => setToast({ text }), []);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 3200);
    return () => window.clearTimeout(timer);
  }, [toast]);
  const [notifEnabled, setNotifEnabled] = useState(
    () =>
      typeof Notification !== "undefined" &&
      Notification.permission === "granted" &&
      localStorage.getItem("krikbuzz:wickets") === "on",
  );

  // Hydrate server-side preferences when signed in
  const prefsQuery = useQuery({
    queryKey: ["preferences", token],
    queryFn: () => api.getPreferences(token!),
    enabled: Boolean(token),
  });

  useEffect(() => {
    if (prefsQuery.data) {
      setPrefs(prefsQuery.data);
      try {
        localStorage.setItem("krikbuzz_prefs", JSON.stringify(prefsQuery.data));
      } catch {
        // ignore
      }
    }
  }, [prefsQuery.data]);

  const handleUpdatePrefs = useCallback(
    (next: UserPreferences) => {
      setPrefs(next);
      try {
        localStorage.setItem("krikbuzz_prefs", JSON.stringify(next));
      } catch {
        // ignore
      }
      if (token) {
        void api
          .savePreferences(next, token)
          .catch(() => announce("Saved locally. Account sync failed."));
      }
    },
    [token, announce],
  );

  const toggleFavoriteTeam = (teamName: string) => {
    const exists = prefs.favorite_teams.includes(teamName);
    handleUpdatePrefs({
      ...prefs,
      favorite_teams: exists
        ? prefs.favorite_teams.filter((x) => x !== teamName)
        : [...prefs.favorite_teams, teamName],
    });
  };

  const toggleFavoritePlayer = (playerId: string) => {
    const exists = prefs.favorite_players.includes(playerId);
    handleUpdatePrefs({
      ...prefs,
      favorite_players: exists
        ? prefs.favorite_players.filter((x) => x !== playerId)
        : [...prefs.favorite_players, playerId],
    });
  };

  const toggleFollowMatch = (matchId: string) => {
    const exists = prefs.followed_matches.includes(matchId);
    announce(exists ? "Match removed from favorites" : "Match added to favorites");
    handleUpdatePrefs({
      ...prefs,
      followed_matches: exists
        ? prefs.followed_matches.filter((x) => x !== matchId)
        : [...prefs.followed_matches, matchId],
    });
  };

  const visibleTab = (tab: MatchSection) => section === tab;
  const live = match?.id === selectedMatchId && match?.status === "live";

  const matchesQuery = useQuery({
    queryKey: ["matches"],
    queryFn: api.listMatches,
    refetchInterval:
      selectedMatchId || activeView === "home" || activeView === "favorites" ? 15000 : false,
    retry: 1,
  });

  const tournamentsQuery = useQuery({
    queryKey: ["tournaments"],
    enabled: !selectedMatchId && activeView === "home",
    queryFn: api.listTournaments,
    staleTime: 60000,
  });

  const scorecardQuery = useQuery({
    queryKey: ["scorecard", selectedMatchId],
    queryFn: () => api.getScorecard(selectedMatchId!),
    enabled: Boolean(selectedMatchId),
    refetchInterval: live ? 60000 : false,
  });

  const analyticsQuery = useQuery({
    queryKey: ["analytics", selectedMatchId],
    queryFn: () => api.getAnalytics(selectedMatchId!),
    enabled: Boolean(selectedMatchId && visibleTab("analytics")),
    refetchInterval: live ? 15000 : false,
  });

  const strategistQuery = useQuery({
    queryKey: ["strategist", selectedMatchId, language],
    retry: false,
    staleTime: 60000,
    queryFn: () => api.getStrategist(selectedMatchId!, language),
    enabled: Boolean(selectedMatchId && visibleTab("ask") && briefingOpen),
  });

  const marketsQuery = useQuery({
    queryKey: ["markets", selectedMatchId, match?.current_cycle],
    queryFn: () => api.getPredictionMarkets(selectedMatchId!),
    enabled: Boolean(selectedMatchId && visibleTab("predict")),
    staleTime: 30000,
  });

  const myMarketsQuery = useQuery({
    queryKey: ["my-markets", selectedMatchId, match?.current_cycle, token],
    queryFn: () => api.getMyMarketPredictions(selectedMatchId!, token!),
    enabled: Boolean(token && selectedMatchId && visibleTab("predict")),
  });

  const commentaryQuery = useQuery({
    queryKey: ["commentary", selectedMatchId],
    queryFn: () => api.getCommentary(selectedMatchId!),
    enabled: Boolean(selectedMatchId),
    staleTime: 15000,
  });

  const playersQuery = useQuery({
    queryKey: ["players", selectedMatchId],
    queryFn: () => api.getPlayers(selectedMatchId!),
    enabled: Boolean(selectedMatchId && visibleTab("squads")),
    staleTime: 60000,
  });

  const leaderboardQuery = useQuery({
    queryKey: ["leaderboard", selectedMatchId],
    queryFn: () => api.getLeaderboard(selectedMatchId!),
    enabled: Boolean(selectedMatchId && visibleTab("predict")),
    refetchInterval: live ? 60000 : false,
  });

  const myPredsQuery = useQuery({
    queryKey: ["my-predictions", selectedMatchId, token],
    queryFn: () => api.getMyPredictions(selectedMatchId!, token!),
    enabled: Boolean(token && selectedMatchId && visibleTab("predict")),
  });

  const chatHistoryQuery = useQuery({
    queryKey: ["chat", selectedMatchId],
    queryFn: () => api.getChat(selectedMatchId!),
    enabled: Boolean(selectedMatchId && visibleTab("chat")),
    staleTime: 15000,
  });

  useEffect(() => {
    if (selectedMatchId && scorecardQuery.data) {
      saveOfflineScorecard(selectedMatchId, scorecardQuery.data);
    }
  }, [selectedMatchId, scorecardQuery.data]);

  useEffect(() => {
    if (match && match.status === "live") {
      document.title = `${match.batting_team} ${match.score.runs}/${match.score.wickets} (${match.score.overs}) · Krikbuzz Live`;
    } else if (match) {
      document.title = `${match.name} · Krikbuzz Live`;
    } else {
      document.title = "Krikbuzz Live — Every Match. Every Format. Every Moment.";
    }
  }, [match]);

  useEffect(() => {
    const items = commentaryQuery.data?.commentary;
    if (items && items.length > 0) {
      setCommentaryBySeq((prev) => {
        const merged = { ...prev };
        for (const c of items) {
          if (!merged[c.ball_seq]) {
            merged[c.ball_seq] = { text: c.commentary, provider: c.provider };
          }
        }
        return merged;
      });
    }
    const latest = commentaryQuery.data?.innings_summaries?.[0];
    if (latest && selectedMatchId) {
      setInningsSummary({
        type: "innings_summary",
        match_id: selectedMatchId,
        cycle: latest.cycle,
        innings: latest.innings,
        batting_team: latest.batting_team,
        headline: latest.headline,
        highlights: latest.highlights,
        top_scorer_name: latest.top_scorer_name,
        top_scorer_runs: latest.top_scorer_runs,
        top_scorer_balls: latest.top_scorer_balls,
        top_bowler_name: latest.top_bowler_name,
        top_bowler_wickets: latest.top_bowler_wickets,
        top_bowler_runs: latest.top_bowler_runs,
        player_of_innings_name: latest.player_of_innings_name,
        hero_image_url: latest.hero_image_url,
        provider: latest.provider,
        timestamp: latest.timestamp,
      });
    }
  }, [commentaryQuery.data, selectedMatchId]);

  const resetMatchState = useCallback(() => {
    setBriefingOpen(false);
    setSection("commentary");
    setMatch(null);
    setBalls([]);
    setCommentaryBySeq({});
    setInningsSummary(null);
    setChatMessages([]);
  }, []);

  useEffect(() => {
    const onPopState = () => {
      const r = getRouteFromPath();
      setActiveView(r.view);
      setSelectedMatchId(r.matchId);
      resetMatchState();
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, [resetMatchState]);

  const navigateView = (view: PlatformView) => {
    const path = view === "home" ? "/" : `/${view}`;
    window.history.pushState({}, "", path);
    setActiveView(view);
    setSelectedMatchId(null);
    resetMatchState();
    if (view !== "players") setFocusedPlayerId(null);
  };

  const handleOpenPlayer = (playerId: string) => {
    setFocusedPlayerId(playerId);
    window.history.pushState({}, "", "/players");
    setActiveView("players");
    setSelectedMatchId(null);
    resetMatchState();
  };

  const handleSelectMatch = (id: string) => {
    if (id === selectedMatchId) return;
    window.history.pushState({}, "", `/match/${encodeURIComponent(id)}`);
    setActiveView("home");
    setSelectedMatchId(id);
    setBriefingOpen(false);
    setSection("commentary");
    setBalls([]);
    setCommentaryBySeq({});
    setInningsSummary(null);
    setChatMessages([]);
    const found = matchesQuery.data?.matches?.find((m) => m.id === id) ?? null;
    setMatch(found);
  };

  useEffect(() => {
    if (!selectedMatchId) return;
    const active = matchesQuery.data?.matches?.find((m) => m.id === selectedMatchId);
    if (active) {
      setMatch((prev) =>
        !prev || prev.id !== active.id || active.last_seq >= prev.last_seq ? active : prev,
      );
      setIsOfflineCache(false);
    } else if (matchesQuery.isError && !match) {
      const snap = loadOfflineSnapshot();
      if (snap && snap.match.id === selectedMatchId) {
        setMatch(snap.match);
        setBalls(snap.balls);
        setIsOfflineCache(true);
      }
    }
  }, [matchesQuery.data, matchesQuery.isError, selectedMatchId, match]);

  useEffect(() => {
    if (chatHistoryQuery.data?.messages) {
      const incoming = chatHistoryQuery.data.messages;
      setChatMessages((prev) => {
        const byId = new Map<string, ChatMessage>();
        for (const m of incoming) byId.set(m.id, m);
        for (const m of prev) byId.set(m.id, m);
        return Array.from(byId.values())
          .sort((a, b) => a.timestamp.localeCompare(b.timestamp))
          .slice(-100);
      });
    }
  }, [chatHistoryQuery.data]);

  useEffect(() => {
    if (match && balls.length > 0 && !isOfflineCache) {
      saveOfflineSnapshot(match, balls.slice(-100));
    }
  }, [match, balls, isOfflineCache]);

  const handleSnapshot = useCallback((snapMatch: MatchInfo, recentBalls: BallEvent[]) => {
    setMatch(snapMatch);
    const currentCycleBalls = recentBalls.filter((b) => b.cycle === snapMatch.current_cycle);
    setBalls(currentCycleBalls);
    setIsOfflineCache(false);
    saveOfflineSnapshot(snapMatch, currentCycleBalls.slice(-100));
    const seedComm: Record<number, { text: string; provider: string }> = {};
    for (const b of currentCycleBalls) {
      if (b.commentary) {
        seedComm[b.seq] = {
          text: b.commentary,
          provider: b.commentary_provider ?? "deterministic",
        };
      }
    }
    setCommentaryBySeq((prev) => ({ ...seedComm, ...prev }));
  }, []);

  const handleBall = useCallback(
    (ball: BallEvent) => {
      setIsOfflineCache(false);
      setBalls((prev) => {
        if (prev.some((b) => b.seq === ball.seq)) return prev;
        // Reset the feed when the match rolls over to a new cycle
        const sameCycle = prev.filter((b) => b.cycle === ball.cycle);
        return [...sameCycle, ball].sort((a, b) => a.seq - b.seq).slice(-350);
      });
      setMatch((m) => {
        if (!m || m.id !== ball.match_id || ball.seq < m.last_seq) return m;
        return {
          ...m,
          status: "live",
          result_text: null,
          ...(ball.innings !== m.current_innings
            ? { batting_team: m.bowling_team, bowling_team: m.batting_team }
            : {}),
          current_cycle: ball.cycle,
          current_innings: ball.innings,
          current_over: ball.over,
          next_predictable_over:
            m.overs_per_innings > 0
              ? Math.min(m.overs_per_innings, ball.over + 1)
              : ball.over + 1,
          last_seq: Math.max(m.last_seq, ball.seq),
          score: ball.score,
          updated_at: ball.timestamp,
        };
      });
      void queryClient.invalidateQueries({ queryKey: ["scorecard", ball.match_id] });
      if (ball.wicket && notifEnabled) notifyWicket(ball);
    },
    [notifEnabled, queryClient],
  );

  const handleCommentary = useCallback((comm: CommentaryEvent) => {
    setCommentaryBySeq((prev) => ({
      ...prev,
      [comm.ball_seq]: { text: comm.commentary, provider: comm.provider },
    }));
  }, []);

  const handleChat = useCallback((msg: ChatMessage) => {
    setChatMessages((prev) => {
      if (prev.some((m) => m.id === msg.id)) return prev;
      return [...prev, msg].slice(-100);
    });
  }, []);

  const handleChatDelete = useCallback((messageId: string) => {
    if (!messageId) return;
    setChatMessages((prev) => prev.filter((m) => m.id !== messageId));
  }, []);

  const handleLeaderboardUpdate = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["leaderboard", selectedMatchId] });
    void queryClient.invalidateQueries({ queryKey: ["my-predictions", selectedMatchId] });
  }, [queryClient, selectedMatchId]);

  const handleMatchStatus = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["matches"] });
    void queryClient.invalidateQueries({ queryKey: ["scorecard", selectedMatchId] });
  }, [queryClient, selectedMatchId]);

  const handleInningsSummary = useCallback((summary: InningsSummaryEvent) => {
    setInningsSummary(summary);
  }, []);

  const { status: wsStatus } = useMatchStream({
    matchId: selectedMatchId,
    onSnapshot: handleSnapshot,
    onBall: handleBall,
    onCommentary: handleCommentary,
    onChat: handleChat,
    onChatDelete: handleChatDelete,
    onLeaderboardUpdate: handleLeaderboardUpdate,
    onMatchStatus: handleMatchStatus,
    onInningsSummary: handleInningsSummary,
  });

  const handleToggleNotifications = async () => {
    if (!("Notification" in window)) return announce("This browser does not support alerts.");
    try {
      const enabled =
        !notifEnabled &&
        (Notification.permission === "granted" ||
          (await Notification.requestPermission()) === "granted");
      if (!notifEnabled && !enabled)
        return announce("Allow notifications in browser settings first.");
      localStorage.setItem("krikbuzz:wickets", enabled ? "on" : "off");
      setNotifEnabled(enabled);
      announce(enabled ? "Wicket alerts enabled" : "Wicket alerts disabled");
    } catch {
      announce("Could not change wicket alerts.");
    }
  };

  const handleSimulateBall = async () => {
    if (!token || !selectedMatchId) return;
    setSimulating(true);
    try {
      await api.simulate(selectedMatchId, token, 1);
    } catch (err) {
      announce(err instanceof Error ? err.message : "Could not simulate ball.");
    } finally {
      setSimulating(false);
    }
  };

  const effectiveScorecard =
    scorecardQuery.data ?? (selectedMatchId ? loadOfflineScorecard(selectedMatchId) : null);

  return (
    <div className={styles.shell} data-match={Boolean(selectedMatchId)}>
      <a href="#main-content" className="skip-link">
        Skip to live match centre
      </a>

      <header className={styles.navbar}>
        <div className={styles.navInner}>
          <div className={styles.brandGroup}>
            <button
              type="button"
              aria-label="Back to matches"
              className={styles.wordmarkBtn}
              onClick={() => navigateView("home")}
            >
              <span className={styles.wordmark}>krikbuzz</span>
              <span className={styles.wordmarkLive}>LIVE</span>
            </button>
            <nav className={styles.navLinks} aria-label="Primary navigation">
              {(
                [
                  ["home", "Matches"],
                  ["tournaments", "Tournaments"],
                  ["teams", "Teams"],
                  ["players", "Players"],
                  ["favorites", "Favorites"],
                ] as const
              ).map(([viewKey, label]) => (
                <button
                  key={viewKey}
                  type="button"
                  className={`${styles.navLink} ${
                    !selectedMatchId && activeView === viewKey ? styles.navLinkActive : ""
                  }`}
                  onClick={() => navigateView(viewKey)}
                >
                  {label}
                </button>
              ))}
            </nav>
          </div>

          <div className={styles.navControls}>
            <button
              type="button"
              className={styles.topIconBtn}
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              title={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              onClick={() => setPreference(theme === "dark" ? "light" : "dark")}
            >
              {theme === "dark" ? (
                <Sun size={16} aria-hidden="true" />
              ) : (
                <Moon size={16} aria-hidden="true" />
              )}
            </button>

            {user ? (
              <div className={styles.authArea}>
                <span className={styles.userName}>
                  {user.role === "admin" && <Shield size={12} aria-hidden="true" />}
                  <span>{user.name}</span>
                  {user.role === "admin" && <span className={styles.adminTag}>ADMIN</span>}
                </span>
                <button
                  type="button"
                  className={styles.topBtn}
                  aria-label={t.logOut}
                  title={t.logOut}
                  onClick={logout}
                >
                  <LogOut size={16} aria-hidden="true" />
                  <span className={styles.hideXs}>{t.logOut}</span>
                </button>
              </div>
            ) : (
              <button
                type="button"
                className={styles.topSignInBtn}
                onClick={() => setAuthOpen(true)}
              >
                <LogIn size={16} aria-hidden="true" />
                <span>{t.signIn}</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {!selectedMatchId && activeView !== "home" && (
        <MatchesStrip
          matches={matchesQuery.data?.matches ?? []}
          selectedId={selectedMatchId ?? ""}
          onSelect={handleSelectMatch}
          onBackHome={() => navigateView("home")}
        />
      )}

      <main id="main-content" className={styles.main}>
        {matchesQuery.isError && !match && selectedMatchId && (
          <div className={styles.errorBanner} role="alert">
            Unable to reach Krikbuzz Live API. Showing cached snapshot if available…
          </div>
        )}

        {selectedMatchId ? (
          <>
            <nav className={styles.matchTabs} role="tablist" aria-label="Match sections">
              {(
                [
                  ["commentary", "Live"],
                  ["predict", "Predict"],
                  ["chat", "Chat"],
                  ["ask", "Ask"],
                  ["scorecard", t.tabScorecard],
                  ["graphs", "Graphs"],
                  ["analytics", "Analytics"],
                  ["squads", t.tabSquads],
                  ["info", "Info"],
                ] as const
              ).map(([key, label]) => {
                const Icon = SECTION_ICONS[key];
                return (
                  <button
                    key={key}
                    type="button"
                    role="tab"
                    aria-selected={section === key}
                    className={`${styles.matchTab} ${section === key ? styles.selectedTab : ""}`}
                    id={`tab-${key}`}
                    aria-controls="match-section"
                    tabIndex={section === key ? 0 : -1}
                    onClick={(event) => {
                      setSection(key);
                      event.currentTarget.scrollIntoView({ block: "nearest", inline: "nearest" });
                    }}
                    onKeyDown={(event) => {
                      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
                      event.preventDefault();
                      const tabs = Array.from(
                        event.currentTarget.parentElement!.querySelectorAll("button"),
                      );
                      const next =
                        event.key === "Home"
                          ? 0
                          : event.key === "End"
                            ? tabs.length - 1
                            : (tabs.indexOf(event.currentTarget) +
                                (event.key === "ArrowRight" ? 1 : -1) +
                                tabs.length) %
                              tabs.length;
                      tabs[next].focus();
                      tabs[next].click();
                    }}
                  >
                    <Icon size={14} aria-hidden="true" />
                    <span>{label}</span>
                  </button>
                );
              })}
            </nav>

            <Scoreboard
              key={selectedMatchId}
              match={match}
              recentBalls={balls}
              scorecard={effectiveScorecard}
              wsStatus={wsStatus}
              isOfflineCache={isOfflineCache}
              notificationsEnabled={notifEnabled}
              onNotice={announce}
              onToggleNotifications={handleToggleNotifications}
              isFollowed={prefs.followed_matches.includes(selectedMatchId)}
              onToggleFollow={() => toggleFollowMatch(selectedMatchId)}
              isAdmin={user?.role === "admin"}
              onSimulateBall={live ? handleSimulateBall : undefined}
              simulating={simulating}
            />

            <section
              className={styles.matchPanel}
              role="tabpanel"
              id="match-section"
              aria-labelledby={`tab-${section}`}
            >
              {section === "commentary" && (
                <BallFeed
                  balls={balls.filter((ball) => ball.cycle === match?.current_cycle)}
                  commentaryBySeq={commentaryBySeq}
                  inningsSummary={
                    inningsSummary?.cycle === match?.current_cycle ? inningsSummary : null
                  }
                  ballsPerOver={match?.format === "HUNDRED" ? 5 : 6}
                />
              )}
              {section === "scorecard" && (
                <>
                  {scorecardQuery.isError && !effectiveScorecard && (
                    <div className={styles.offlineBanner} role="alert">
                      Unable to load scorecard.{" "}
                      <button type="button" onClick={() => void scorecardQuery.refetch()}>
                        Retry
                      </button>
                    </div>
                  )}
                  <Scorecard
                    key={selectedMatchId}
                    scorecard={effectiveScorecard}
                    loading={scorecardQuery.isLoading && !effectiveScorecard}
                  />
                </>
              )}
              {section === "analytics" && (
                <>
                  {analyticsQuery.isError && (
                    <div className={styles.offlineBanner} role="alert">
                      Unable to load analytics.{" "}
                      <button type="button" onClick={() => void analyticsQuery.refetch()}>
                        Retry
                      </button>
                    </div>
                  )}
                  <AnalyticsPanel
                    key={selectedMatchId}
                    analytics={analyticsQuery.data ?? null}
                    loading={analyticsQuery.isLoading}
                  />
                </>
              )}
              {section === "graphs" && (
                <MatchCharts
                  key={selectedMatchId}
                  scorecard={effectiveScorecard}
                  oversPerInnings={match?.overs_per_innings ?? 20}
                />
              )}
              {section === "squads" && (
                <Squads
                  players={playersQuery.data?.players ?? []}
                  loading={playersQuery.isLoading}
                />
              )}
              {section === "info" && <MatchInfoTab match={match} scorecard={effectiveScorecard} />}
              {section === "predict" && (
                <div className={styles.stack}>
                  <Prediction
                    key={selectedMatchId}
                    match={match}
                    token={token}
                    myPredictions={myPredsQuery.data?.predictions ?? []}
                    totalPoints={myPredsQuery.data?.total_points ?? 0}
                    exactHits={myPredsQuery.data?.exact_hits ?? 0}
                    currentOverStarted={Boolean(
                      match &&
                        balls.some(
                          (b) =>
                            b.cycle === match.current_cycle &&
                            b.innings === match.current_innings &&
                            b.over === match.next_predictable_over,
                        ),
                    )}
                    onRequireAuth={() => setAuthOpen(true)}
                    onSubmitted={() => {
                      void queryClient.invalidateQueries({
                        queryKey: ["my-predictions", selectedMatchId],
                      });
                      void queryClient.invalidateQueries({
                        queryKey: ["leaderboard", selectedMatchId],
                      });
                    }}
                  />
                  {leaderboardQuery.isError && (
                    <div className={styles.offlineBanner} role="alert">
                      Unable to load leaderboard.{" "}
                      <button type="button" onClick={() => void leaderboardQuery.refetch()}>
                        Retry
                      </button>
                    </div>
                  )}
                  <Leaderboard
                    entries={leaderboardQuery.data?.leaderboard ?? []}
                    loading={leaderboardQuery.isLoading}
                    currentUserId={user?.id}
                  />
                  {marketsQuery.isError && (
                    <div className={styles.offlineBanner} role="alert">
                      Unable to load prediction markets.{" "}
                      <button type="button" onClick={() => void marketsQuery.refetch()}>
                        Retry
                      </button>
                    </div>
                  )}
                  <MarketPredictions
                    matchId={selectedMatchId}
                    currentInnings={match?.current_innings}
                    markets={marketsQuery.data?.markets ?? []}
                    myPicks={myMarketsQuery.data?.predictions ?? []}
                    disclaimer={marketsQuery.data?.disclaimer}
                    token={token}
                    onRequireAuth={() => setAuthOpen(true)}
                    onSubmitted={() => {
                      void queryClient.invalidateQueries({
                        queryKey: ["my-markets", selectedMatchId],
                      });
                    }}
                  />
                </div>
              )}
              <div hidden={section !== "ask"} className={styles.stack}>
                <AskMatch
                  key={selectedMatchId + (user?.id ?? "")}
                  matchId={selectedMatchId}
                  token={token}
                  onRequireAuth={() => setAuthOpen(true)}
                />
                <details
                  className={styles.disclosure}
                  open={briefingOpen}
                  onToggle={(event) => setBriefingOpen(event.currentTarget.open)}
                >
                  <summary>AI tactical briefing</summary>
                  {strategistQuery.isError && (
                    <div className={styles.offlineBanner} role="alert">
                      Unable to load AI briefing.{" "}
                      <button type="button" onClick={() => void strategistQuery.refetch()}>
                        Retry
                      </button>
                    </div>
                  )}
                  <AIStrategist
                    report={strategistQuery.data ?? null}
                    loading={strategistQuery.isLoading}
                  />
                </details>
              </div>
              {section === "chat" && (
                <>
                  {chatHistoryQuery.isError && (
                    <div className={styles.offlineBanner} role="alert">
                      Unable to load chat history.{" "}
                      <button type="button" onClick={() => void chatHistoryQuery.refetch()}>
                        Retry
                      </button>
                    </div>
                  )}
                  <FanChat
                    key={selectedMatchId}
                    matchId={selectedMatchId}
                    messages={chatMessages}
                    token={token}
                    currentUserId={user?.id}
                    onRequireAuth={() => setAuthOpen(true)}
                  />
                </>
              )}
            </section>
          </>
        ) : activeView === "tournaments" ? (
          <TournamentCentre onOpenMatch={handleSelectMatch} />
        ) : activeView === "teams" ? (
          <TeamsDirectory
            favoriteTeams={prefs.favorite_teams}
            onToggleFavoriteTeam={toggleFavoriteTeam}
            onOpenMatch={handleSelectMatch}
            onOpenPlayer={handleOpenPlayer}
          />
        ) : activeView === "players" ? (
          <PlayersDirectory
            initialPlayerId={focusedPlayerId}
            favoritePlayers={prefs.favorite_players}
            onToggleFavoritePlayer={toggleFavoritePlayer}
            onOpenMatch={handleSelectMatch}
          />
        ) : activeView === "favorites" ? (
          <FavoritesDashboard
            prefs={prefs}
            matches={matchesQuery.data?.matches ?? []}
            isSignedIn={Boolean(user)}
            onUpdatePrefs={handleUpdatePrefs}
            onOpenMatch={handleSelectMatch}
            onOpenPlayer={handleOpenPlayer}
            onRequireAuth={() => setAuthOpen(true)}
          />
        ) : (
          <MatchesHome
            matches={matchesQuery.data?.matches ?? []}
            tournaments={tournamentsQuery.data?.tournaments ?? []}
            favoriteTeams={prefs.favorite_teams}
            loading={matchesQuery.isLoading}
            onOpenMatch={handleSelectMatch}
            onNavigate={navigateView}
          />
        )}
      </main>

      <div role="status" aria-live="polite" aria-atomic="true" className={styles.toast}>
        {toast && (
          <button type="button" onClick={() => setToast(null)}>
            {toast.text} <span aria-hidden="true">×</span>
          </button>
        )}
      </div>
      <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} />
    </div>
  );
}
export default App;
