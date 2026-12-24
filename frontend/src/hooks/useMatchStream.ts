import { useEffect, useRef, useState } from "react";
import { api, getWebSocketUrl } from "../services/api";
import type {
  BallEvent,
  ChatMessage,
  CommentaryEvent,
  InningsSummaryEvent,
  MatchInfo,
  WsConnectionState,
} from "../types";

export interface UseMatchStreamOptions {
  matchId: string | null;
  onSnapshot?: (match: MatchInfo, recentBalls: BallEvent[]) => void;
  onBall: (ball: BallEvent) => void;
  onCommentary: (commentary: CommentaryEvent) => void;
  onChat: (msg: ChatMessage) => void;
  onChatDelete?: (messageId: string) => void;
  onLeaderboardUpdate: () => void;
  onMatchStatus: () => void;
  onInningsSummary: (summary: InningsSummaryEvent) => void;
}

export function useMatchStream(options: UseMatchStreamOptions) {
  const { matchId } = options;
  const [status, setStatus] = useState<WsConnectionState>("connecting");
  const lastSeqRef = useRef<number | null>(null);
  const seenSeqsRef = useRef<Set<number>>(new Set());
  const callbacksRef = useRef(options);
  callbacksRef.current = options;

  useEffect(() => {
    lastSeqRef.current = null;
    seenSeqsRef.current = new Set();
    if (!matchId) {
      setStatus("offline");
      return;
    }
    let active = true;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let pingTimer: number | null = null;
    let retryAttempt = 0;

    const connect = () => {
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      if (!active) return;
      const isReconnect = lastSeqRef.current !== null;
      setStatus(isReconnect ? "reconnecting" : "connecting");

      const url = getWebSocketUrl(
        matchId,
        isReconnect && lastSeqRef.current !== null ? lastSeqRef.current : undefined,
      );
      socket = new WebSocket(url);

      socket.onopen = () => {
        if (reconnectTimer !== null) {
          window.clearTimeout(reconnectTimer);
          reconnectTimer = null;
        }
        if (!active) return;
        retryAttempt = 0;
        setStatus("live");
        pingTimer = window.setInterval(() => {
          if (socket?.readyState === WebSocket.OPEN) {
            socket.send("ping");
          }
        }, 25000);
      };

      socket.onmessage = (event) => {
        if (reconnectTimer !== null) {
          window.clearTimeout(reconnectTimer);
          reconnectTimer = null;
        }
        if (!active) return;
        let data: Record<string, unknown>;
        try {
          data = JSON.parse(event.data);
        } catch {
          return;
        }
        const type = String(data.type ?? "");
        if (type === "snapshot") {
          const snapSeq = Number(data.last_seq ?? 0);
          const recentBalls = (data.recent_balls as BallEvent[]) ?? [];
          lastSeqRef.current = Math.max(lastSeqRef.current ?? 0, snapSeq);
          for (const b of recentBalls) {
            seenSeqsRef.current.add(b.seq);
          }
          callbacksRef.current.onSnapshot?.(data.match as MatchInfo, recentBalls);
        } else if (type === "ball") {
          const ball = data as unknown as BallEvent;
          if (seenSeqsRef.current.has(ball.seq)) {
            return;
          }
          seenSeqsRef.current.add(ball.seq);
          if (seenSeqsRef.current.size > 500) {
            const oldest = seenSeqsRef.current.values().next().value;
            if (oldest !== undefined) seenSeqsRef.current.delete(oldest);
          }
          const prevSeq = lastSeqRef.current;
          lastSeqRef.current = Math.max(prevSeq ?? 0, ball.seq);
          if (prevSeq !== null && ball.seq > prevSeq + 1) {
            void api
              .getBalls(matchId, prevSeq)
              .then((res) => {
                if (reconnectTimer !== null) {
                  window.clearTimeout(reconnectTimer);
                  reconnectTimer = null;
                }
                if (!active) return;
                for (const missed of res.balls) {
                  if (!seenSeqsRef.current.has(missed.seq)) {
                    seenSeqsRef.current.add(missed.seq);
                    lastSeqRef.current = Math.max(lastSeqRef.current ?? 0, missed.seq);
                    callbacksRef.current.onBall(missed);
                  }
                }
              })
              .catch(() => {});
          }
          callbacksRef.current.onBall(ball);
        } else if (type === "commentary") {
          callbacksRef.current.onCommentary(data as unknown as CommentaryEvent);
        } else if (type === "chat") {
          callbacksRef.current.onChat(data as unknown as ChatMessage);
        } else if (type === "chat_delete") {
          callbacksRef.current.onChatDelete?.(String(data.id ?? ""));
        } else if (type === "leaderboard_update") {
          callbacksRef.current.onLeaderboardUpdate();
        } else if (type === "match_status") {
          callbacksRef.current.onMatchStatus();
        } else if (type === "innings_summary") {
          callbacksRef.current.onInningsSummary(data as unknown as InningsSummaryEvent);
        }
      };

      socket.onclose = () => {
        if (pingTimer !== null) {
          window.clearInterval(pingTimer);
          pingTimer = null;
        }
        if (reconnectTimer !== null) {
          window.clearTimeout(reconnectTimer);
          reconnectTimer = null;
        }
        if (!active) return;
        setStatus(navigator.onLine ? "reconnecting" : "offline");
        const delay = Math.min(8000, 600 * Math.pow(1.6, retryAttempt));
        retryAttempt += 1;
        reconnectTimer = window.setTimeout(connect, delay);
      };

      socket.onerror = () => {
        socket?.close();
      };
    };

    const handleOnline = () => {
      if (active && (!socket || socket.readyState === WebSocket.CLOSED)) {
        if (reconnectTimer !== null) {
          window.clearTimeout(reconnectTimer);
          reconnectTimer = null;
        }
        connect();
      }
    };
    const handleOffline = () => {
      if (active) setStatus("offline");
    };

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    connect();

    return () => {
      active = false;
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      if (pingTimer !== null) window.clearInterval(pingTimer);
      socket?.close();
    };
  }, [matchId]);

  return { status, lastSeqRef };
}
