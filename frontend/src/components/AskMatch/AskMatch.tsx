import { useEffect, useRef, useState, type FormEvent } from "react";
import { Bot, Loader2, MessageCircleQuestion, Mic, MicOff, RotateCcw, Send } from "lucide-react";
import { usePreferences } from "../../features/prefs/PreferencesContext";
import { getSpeechLocale } from "../../utils/cricket";
import { ApiError, api } from "../../services/api";
import type { AskResponse } from "../../types";
import styles from "./AskMatch.module.css";

export interface AskMatchProps {
  matchId: string;
  token: string | null;
  onRequireAuth: () => void;
}

const SUGGESTIONS = [
  "Who is the highest scorer?",
  "How many dot balls in this match?",
  "What is the powerplay score?",
  "Who took the most wickets?",
  "What type of match is this?",
];

interface QAItem {
  id: string;
  question: string;
  status: "pending" | "done" | "error";
  response?: AskResponse;
  error?: string;
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  start: () => void;
  abort?: () => void;
  stop: () => void;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
}

function getSpeechRecognitionCtor(): (new () => SpeechRecognitionLike) | null {
  if (typeof window === "undefined") return null;
  const win = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

export function AskMatch({ matchId, token, onRequireAuth }: AskMatchProps) {
  const { t, language } = usePreferences();
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<QAItem[]>([]);

  const [listening, setListening] = useState(false);
  const endRef = useRef<HTMLDivElement | null>(null);

  const speechSupported = Boolean(getSpeechRecognitionCtor());

  useEffect(() => {
    if (typeof endRef.current?.scrollIntoView === "function") {
      endRef.current.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [history]);

  const submitQuestion = async (raw: string, retryId?: string) => {
    if (!token) {
      onRequireAuth();
      return;
    }
    const q = raw.trim();
    if (!q || loading) return;

    const itemId = retryId ?? `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setLoading(true);
    setError(null);
    if (!retryId) {
      setQuestion("");
    }

    // Immediately show user bubble + pending assistant thinking bubble
    setHistory((prev) => {
      if (retryId) {
        return prev.map((item) =>
          item.id === retryId ? { ...item, status: "pending", error: undefined } : item,
        );
      }
      return [...prev, { id: itemId, question: q, status: "pending" as const }].slice(-12);
    });

    try {
      const response = await api.askMatch(matchId, q, token, language);
      setHistory((prev) =>
        prev.map((item) => (item.id === itemId ? { ...item, status: "done", response } : item)),
      );
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "Could not reach match assistant.";
      setHistory((prev) =>
        prev.map((item) =>
          item.id === itemId ? { ...item, status: "error", error: message } : item,
        ),
      );
    } finally {
      setLoading(false);
    }
  };

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  useEffect(() => {
    return () => {
      recognitionRef.current?.abort?.();
      recognitionRef.current = null;
    };
  }, []);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submitQuestion(question);
  };

  const handleVoiceInput = () => {
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) return;
    recognitionRef.current?.abort?.();
    const recognition = new Ctor();
    recognitionRef.current = recognition;
    recognition.lang = getSpeechLocale(language);
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    setListening(true);
    setError(null);
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript ?? "";
      if (transcript) {
        setQuestion(transcript);
        void submitQuestion(transcript);
      }
    };
    recognition.onerror = () => {
      setListening(false);
      setError("Voice capture failed. Please type your question instead.");
    };
    recognition.onend = () => setListening(false);
    try {
      recognition.start();
    } catch {
      setListening(false);
      setError("Voice capture could not be started. Please type your question instead.");
    }
  };

  return (
    <section className={styles.card} aria-label={t.askMatch}>
      <header className={styles.header}>
        <h2 className={styles.title}>
          <MessageCircleQuestion size={16} aria-hidden="true" />
          {t.askMatch}
        </h2>
      </header>

      <div className={styles.suggestions} role="group" aria-label="Quick questions">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            type="button"
            className={styles.chip}
            disabled={loading}
            onClick={() => void submitQuestion(s)}
          >
            {s}
          </button>
        ))}
      </div>

      <div className={styles.chatThread} role="log" aria-live="polite">
        {history.length === 0 ? (
          <div className={styles.emptyState}>
            <p className={styles.empty}>{t.askHint}</p>
          </div>
        ) : (
          history.map((item) => {
            return (
              <div key={item.id} className={styles.turnGroup}>
                <div className={styles.userRow}>
                  <div className={styles.userBubble}>{item.question}</div>
                </div>

                <div className={styles.botRow}>
                  <span className={styles.botAvatar} aria-hidden="true">
                    <Bot size={14} />
                  </span>
                  <div className={styles.botBubble}>
                    {item.status === "pending" && (
                      <div className={styles.thinking}>
                        <span className={styles.dots} aria-hidden="true">
                          <span />
                          <span />
                          <span />
                        </span>
                        <span>{t.checkingStats}</span>
                      </div>
                    )}

                    {item.status === "error" && (
                      <div className={styles.errInline}>
                        <span>{item.error}</span>
                        <button
                          type="button"
                          className={styles.retryBtn}
                          onClick={() => void submitQuestion(item.question, item.id)}
                          disabled={loading}
                        >
                          <RotateCcw size={12} aria-hidden="true" />
                          Retry
                        </button>
                      </div>
                    )}

                    {item.status === "done" && item.response && (
                      <p className={styles.a}>
                        {!item.response.grounded &&
                        ["text_to_sql", "unsupported"].includes(item.response.intent)
                          ? t.dataUnavailable
                          : item.response.answer}
                      </p>
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}
        <div ref={endRef} />
      </div>

      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      <form className={styles.form} onSubmit={handleSubmit}>
        <label htmlFor="ask-match-input" className="sr-only">
          {t.askMatch}
        </label>
        <input
          id="ask-match-input"
          className={styles.input}
          type="text"
          maxLength={300}
          placeholder={token ? t.askPlaceholder : t.askPlaceholderSignedOut}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        {speechSupported && (
          <button
            type="button"
            className={`${styles.micBtn} ${listening ? styles.micListening : ""}`}
            onClick={handleVoiceInput}
            disabled={listening || loading}
            aria-label={listening ? "Listening" : "Ask using voice"}
          >
            {listening ? <MicOff size={15} /> : <Mic size={15} />}
          </button>
        )}
        <button
          type="submit"
          className={styles.sendBtn}
          disabled={loading || (Boolean(token) && !question.trim())}
          aria-label="Submit question"
        >
          {loading ? (
            <Loader2 size={15} className={styles.spin} aria-hidden="true" />
          ) : (
            <Send size={15} aria-hidden="true" />
          )}
        </button>
      </form>
    </section>
  );
}
