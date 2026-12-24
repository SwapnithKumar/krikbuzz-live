import { useEffect, useRef, useState, type FormEvent } from "react";
import { Loader2, MessageSquare, Send, ShieldCheck } from "lucide-react";
import { Avatar } from "../shared";
import { ApiError, api } from "../../services/api";
import type { ChatMessage } from "../../types";
import styles from "./FanChat.module.css";

export interface FanChatProps {
  matchId: string;
  messages: ChatMessage[];
  token: string | null;
  currentUserId?: string | null;
  onRequireAuth: () => void;
}

interface PendingChat {
  tempId: string;
  text: string;
  confirmedId?: string;
}

export function FanChat({ matchId, messages, token, currentUserId, onRequireAuth }: FanChatProps) {
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [pending, setPending] = useState<PendingChat[]>([]);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  // Prune optimistic messages once the real WebSocket message arrives
  useEffect(() => {
    setPending((prev) => {
      const next = prev.filter(
        (p) => !p.confirmedId || !messages.some((m) => m.id === p.confirmedId),
      );
      return next.length === prev.length ? prev : next;
    });
  }, [messages]);

  const visiblePending = pending.filter(
    (p) => !p.confirmedId || !messages.some((m) => m.id === p.confirmedId),
  );

  useEffect(() => {
    if (typeof endRef.current?.scrollIntoView === "function") {
      endRef.current.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [messages.length, visiblePending.length]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) {
      onRequireAuth();
      return;
    }
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    const tempId = `pending-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setSending(true);
    setError(null);
    setText("");
    setPending((prev) => [...prev, { tempId, text: trimmed }]);

    try {
      const saved = await api.postChat(matchId, trimmed, token);
      setPending((prev) =>
        prev.map((p) => (p.tempId === tempId ? { ...p, confirmedId: saved.id } : p)),
      );
    } catch (err) {
      setPending((prev) => prev.filter((p) => p.tempId !== tempId));
      setText(trimmed);
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Failed to send message. Please retry.");
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <section className={styles.card} aria-label="Moderated live fan chat">
      <header className={styles.header}>
        <h2 className={styles.title}>
          <MessageSquare size={17} aria-hidden="true" />
          Fan Chat
        </h2>
        <span
          className={styles.modBadge}
          title="Protected by AI moderation and 5 msg/10s rate limit"
        >
          <ShieldCheck size={13} aria-hidden="true" />
          AI Moderated
        </span>
      </header>

      <div className={styles.messages} role="log" aria-live="polite">
        {messages.length === 0 && visiblePending.length === 0 ? (
          <div className={styles.empty}>
            <MessageSquare size={28} aria-hidden="true" />
            <strong>Start the conversation</strong>
            <span>Share your take on the match.</span>
          </div>
        ) : (
          <>
            {messages.map((msg) => {
              const isMine = currentUserId && msg.user_id === currentUserId;
              const timeStr = new Date(msg.timestamp).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              });
              return (
                <div key={msg.id} className={`${styles.bubble} ${isMine ? styles.bubbleMine : ""}`}>
                  <div className={styles.meta}>
                    <Avatar name={msg.user_name} src={msg.user_avatar_url} size="sm" />
                    <span className={styles.author}>{msg.user_name}</span>
                    <time className={styles.time}>{timeStr}</time>
                  </div>
                  <p className={styles.text}>{msg.text}</p>
                </div>
              );
            })}
            {visiblePending.map((p) => (
              <div
                key={p.tempId}
                className={`${styles.bubble} ${styles.bubbleMine} ${styles.bubblePending}`}
              >
                <div className={styles.meta}>
                  <Avatar name="You" size="sm" />
                  <span className={styles.author}>You</span>
                  <span className={styles.sendingTag}>
                    <Loader2 size={11} className={styles.spin} aria-hidden="true" />
                    {p.confirmedId ? "Delivering…" : "Sending…"}
                  </span>
                </div>
                <p className={styles.text}>{p.text}</p>
              </div>
            ))}
          </>
        )}
        <div ref={endRef} />
      </div>

      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      <form className={styles.form} onSubmit={handleSubmit}>
        <label htmlFor="fan-chat-input" className="sr-only">
          Send a chat message
        </label>
        <input
          id="fan-chat-input"
          className={styles.input}
          type="text"
          maxLength={500}
          placeholder={token ? "Share your reaction… (max 5 / 10s)" : "Sign in to join fan chat…"}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <button
          type="submit"
          className={styles.sendBtn}
          disabled={sending || (Boolean(token) && !text.trim())}
          aria-label="Send message"
        >
          {sending ? (
            <Loader2 size={16} className={styles.spin} aria-hidden="true" />
          ) : (
            <Send size={16} aria-hidden="true" />
          )}
        </button>
      </form>
    </section>
  );
}
