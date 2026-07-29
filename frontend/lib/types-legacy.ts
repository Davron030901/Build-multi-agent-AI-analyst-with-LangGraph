/**
 * Wire format shared with the FastAPI backend (`backend/app/api.py`).
 * Every SSE frame is one of these, discriminated on `type`.
 */

export type AgentNode =
  | "condense"
  | "memory"
  | "supervisor"
  | "retriever"
  | "web"
  | "data"
  | "code"
  | "generate"
  | "critic"
  | "aborted";

export interface Source {
  kind: "document" | "web" | "sql" | "code" | "memory";
  title: string;
  ref: string;
}

export interface StepEvent {
  type: "step";
  node: AgentNode;
  /** Human-readable heading, e.g. "Querying the database". */
  title: string;
  /** Raw trace entry from AgentState.steps, e.g. "data(sql)". */
  label: string;
  /** The one line worth showing: the SQL, the code output, the critic's reason. */
  detail?: string | null;
}

export interface AnswerEvent {
  type: "answer";
  question: string;
  resolved_question: string;
  answer: string;
  steps: string[];
  sources: Source[];
  approved: boolean;
  revisions: number;
  sql_result?: string | null;
  code_result?: string | null;
  memory_used: string[];
}

export interface ErrorEvent {
  type: "error";
  message: string;
}

export interface DoneEvent {
  type: "done";
}

export type ServerEvent = StepEvent | AnswerEvent | ErrorEvent | DoneEvent;

/** One turn rendered in the transcript. */
export interface Turn {
  id: string;
  question: string;
  steps: StepEvent[];
  answer?: AnswerEvent;
  error?: string;
  /** True while the graph is still running for this turn. */
  running: boolean;
}

export interface BackendConfig {
  agents: string[];
  web_search_enabled: boolean;
  tracing_enabled: boolean;
  max_revisions: number;
  model: string;
}
