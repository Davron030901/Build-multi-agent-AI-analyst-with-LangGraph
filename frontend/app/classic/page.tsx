"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { AgentTrace } from "./components/AgentTrace";
import { AnswerCard } from "./components/AnswerCard";
import { API_URL, clearSession, fetchConfig, streamAsk } from "@/lib/api";
import type { AnswerEvent, BackendConfig, StepEvent, Turn } from "@/lib/types-legacy";

import "./classic.css";

/** Starters chosen to exercise a different routing path each. */
const STARTERS = [
  { tag: "SQL + docs", text: "How many customers churned in Q3 2025, and why did they leave?" },
  { tag: "Documents", text: "What is our first-response target for a P1 support ticket?" },
  { tag: "SQL", text: "Which industry lost the most customers in 2025?" },
  { tag: "Code", text: "If MRR grows from 98,000 to 141,000 over 24 months, what is the compound monthly growth rate?" },
];

export default function Home() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [running, setRunning] = useState(false);
  const [config, setConfig] = useState<BackendConfig | null>(null);
  const [reachable, setReachable] = useState<boolean | null>(null);

  // One session id per browser tab, so long-term memory scopes correctly.
  const sessionRef = useRef<string>("");
  if (!sessionRef.current) {
    sessionRef.current = `web-${Math.random().toString(36).slice(2, 12)}`;
  }

  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchConfig().then((c) => {
      setConfig(c);
      setReachable(c !== null);
    });
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns]);

  const submit = useCallback(
    async (question: string) => {
      const trimmed = question.trim();
      if (!trimmed || running) return;

      const id = `${Date.now()}`;
      setInput("");
      setRunning(true);
      setTurns((prev) => [
        ...prev,
        { id, question: trimmed, steps: [], running: true },
      ]);

      const patch = (changes: Partial<Turn>) =>
        setTurns((prev) =>
          prev.map((t) => (t.id === id ? { ...t, ...changes } : t)),
        );

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        for await (const event of streamAsk(
          trimmed,
          sessionRef.current,
          controller.signal,
        )) {
          if (event.type === "step") {
            setTurns((prev) =>
              prev.map((t) =>
                t.id === id ? { ...t, steps: [...t.steps, event as StepEvent] } : t,
              ),
            );
          } else if (event.type === "answer") {
            patch({ answer: event as AnswerEvent });
          } else if (event.type === "error") {
            patch({ error: event.message });
          }
        }
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          patch({
            error:
              (err as Error).message ||
              `Could not reach the backend at ${API_URL}.`,
          });
        }
      } finally {
        patch({ running: false });
        setRunning(false);
        abortRef.current = null;
      }
    },
    [running],
  );

  const reset = useCallback(async () => {
    abortRef.current?.abort();
    await clearSession(sessionRef.current);
    sessionRef.current = `web-${Math.random().toString(36).slice(2, 12)}`;
    setTurns([]);
    setRunning(false);
  }, []);

  return (
    // `classic-root` scopes this route's stylesheet. Its variables (--bg, --ink,
    // --surface …) predate the lamplit token layer and collide with it by name,
    // so classic.css declares them on this class instead of on :root.
    <div className="classic-root">
      <main className="shell">
        <header className="masthead">
          <div>
            <h1>Multi-Agent AI Analyst</h1>
            <p>
              A supervisor delegates to specialists — documents, web, SQL, code —
              and a critic verifies the answer before you see it.
            </p>
          </div>
          <div className="pills">
            <span className={`pill ${reachable ? "on" : "off"}`}>
              {reachable === null
                ? "connecting…"
                : reachable
                  ? "backend up"
                  : "backend unreachable"}
            </span>
            {config?.model && <span className="pill">{config.model}</span>}
            <span className={`pill ${config?.web_search_enabled ? "on" : "off"}`}>
              web {config?.web_search_enabled ? "on" : "off"}
            </span>
            <span className={`pill ${config?.tracing_enabled ? "on" : "off"}`}>
              tracing {config?.tracing_enabled ? "on" : "off"}
            </span>
          </div>
        </header>

        {reachable === false && (
          <div className="error" role="alert">
            Cannot reach the backend at <code>{API_URL}</code>. Start it with{" "}
            <code>uvicorn app.api:app --port 8000</code> from{" "}
            <code>backend/</code>, or set <code>NEXT_PUBLIC_API_URL</code> to
            your deployed URL.
          </div>
        )}

        {turns.length === 0 && reachable !== false && (
          <section>
            <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>
              Ask about Northwind Analytics — a fictional supply-chain SaaS with
              5 internal documents and a 140-customer database. Try one:
            </p>
            <div className="starters">
              {STARTERS.map((s) => (
                <button
                  key={s.text}
                  className="starter"
                  onClick={() => submit(s.text)}
                  disabled={running}
                >
                  <span className="tag">{s.tag}</span>
                  {s.text}
                </button>
              ))}
            </div>
          </section>
        )}

        {turns.map((turn) => (
          <article className="turn" key={turn.id}>
            <div className="question">{turn.question}</div>
            <AgentTrace steps={turn.steps} running={turn.running} />
            {turn.error && (
              <div className="error" role="alert">
                {turn.error}
              </div>
            )}
            {turn.answer && <AnswerCard answer={turn.answer} />}
          </article>
        ))}

        <div ref={bottomRef} />
      </main>

      <div className="composer">
        <div className="composer-inner">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit(input);
              }
            }}
            placeholder="Ask a question… (Enter to send, Shift+Enter for a new line)"
            rows={1}
            disabled={running}
            aria-label="Question"
          />
          <button
            className="btn"
            onClick={() => submit(input)}
            disabled={running || !input.trim()}
          >
            {running ? "Working…" : "Ask"}
          </button>
          {turns.length > 0 && (
            <button className="btn ghost" onClick={reset} title="Clear this session's memory">
              Reset
            </button>
          )}
        </div>
        <p className="hint">
          Follow-ups work — ask “and how many in Q4 of that same year?” after a
          question to see long-term memory resolve the reference.
        </p>
      </div>
    </div>
  );
}
