/**
 * The wire contract. Every component reads these types and nothing else, so
 * swapping `mock-stream` for the live SSE endpoint changes one import.
 */

export type AgentName = "supervisor" | "retriever" | "web" | "data" | "code" | "critic";

/** A retrieved document chunk (Retriever). */
export interface Chunk {
  document: string;
  page?: number;
  relevance: number; // 0..1
  text: string;
  /** The sentence that actually matched, highlighted in the Sources tab. */
  matched?: string;
}

/** The result of one read-only query (Data). */
export interface SqlResult {
  sql: string;
  columns: string[];
  rows: (string | number | null)[][];
  rowCount: number;
  readOnly: true;
  ms: number;
}

/** The result of one sandboxed run (Code). */
export interface CodeResult {
  language: "python";
  source: string;
  stdout: string;
  chart?: { kind: "bar" | "line"; data: { label: string; value: number }[] };
  ms: number;
}

export interface Source {
  id: number;
  kind: "document" | "web" | "sql" | "code";
  title: string;
  ref: string;
}

export type AgentEvent =
  | { type: "plan"; next: AgentName | "finish" }
  | { type: "step_start"; agent: AgentName; step: number }
  | { type: "token"; agent: AgentName; text: string }
  | { type: "evidence"; agent: AgentName; payload: Chunk[] | SqlResult | CodeResult }
  | { type: "step_end"; agent: AgentName; ms: number; tokens: number }
  | { type: "critic"; ok: boolean; reason: string; revision: number }
  | { type: "answer"; text: string; sources: Source[] }
  | { type: "error"; agent: AgentName; message: string };

/** Lifecycle of one lamp on the filament. */
export type StepStatus = "pending" | "running" | "done" | "failed";

export interface StepState {
  id: string;
  agent: AgentName;
  step: number;
  status: StepStatus;
  ms?: number;
  tokens?: number;
  /** Which revision produced this step — 1 is the first pass. */
  revision: number;
  evidence?: Chunk[] | SqlResult | CodeResult;
  error?: string;
}

export type RunStatus = "idle" | "streaming" | "revising" | "done" | "failed";

// ── narrowing helpers, so components never cast ──────────────────────────
export const isChunks = (p: unknown): p is Chunk[] => Array.isArray(p);
export const isSql = (p: unknown): p is SqlResult =>
  !!p && typeof p === "object" && "sql" in p;
export const isCode = (p: unknown): p is CodeResult =>
  !!p && typeof p === "object" && "source" in p;
