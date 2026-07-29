/**
 * A recorded run, replayed with realistic timings.
 *
 * Every screen must be demoable with no backend running, so this is the
 * default source in development and the fixture for the landing hero's loop.
 * The content is a real run against the Northwind Analytics dataset — the
 * figures, the SQL and the critic's reason are what the system actually
 * produced, not invented filler, so timing and text lengths are honest.
 */

import type { AgentEvent, Chunk, CodeResult, SqlResult } from "./types";

/** One recorded event plus the gap before it. */
interface Timed {
  after: number; // ms to wait before emitting
  event: AgentEvent;
}

const CHUNKS: Chunk[] = [
  {
    document: "02_q3_2025_business_review.md",
    page: 1,
    relevance: 0.685,
    matched:
      "It degraded forecast accuracy for customers with strong weekly seasonality — predominantly Retail accounts.",
    text: "Three causes account for the overwhelming majority of Q3 churn. On 2025-06-18 we shipped a change to the demand model's seasonality handling. It degraded forecast accuracy for customers with strong weekly seasonality — predominantly Retail accounts. Mean absolute percentage error rose from about 11% to about 19%, and stayed there for five weeks before we identified and reverted it on 2025-07-24.",
  },
  {
    document: "02_q3_2025_business_review.md",
    page: 1,
    relevance: 0.658,
    matched: "Q3 2025 was the worst retention quarter in company history.",
    text: "Q3 2025 was the worst retention quarter in company history. We lost more customers in a single quarter than in the whole of 2024. New bookings were roughly on plan, but they were almost entirely offset by churn, so net customer growth was close to flat.",
  },
  {
    document: "05_churn_postmortem_2025.md",
    page: 2,
    relevance: 0.585,
    matched:
      "Forecasting is a trust product: a planner who is burned once reverts to spreadsheets.",
    text: "The damage was disproportionate to the duration. Forecasting is a trust product: a planner who is burned once reverts to spreadsheets and does not come back just because a dashboard says accuracy recovered. Median time from the regression to cancellation was about nine weeks.",
  },
  {
    document: "05_churn_postmortem_2025.md",
    page: 3,
    relevance: 0.523,
    matched: "Accounts live within 14 days churned at roughly a third the rate.",
    text: "Target time-to-first-forecast is 14 days. 2025 Enterprise median was 31 days; P90 was 58 days. Accounts live within 14 days churned at roughly a third the rate of accounts that took over 30 days.",
  },
];

const SQL_RESULT: SqlResult = {
  sql: `-- answering: How many customers churned in Q3 2025?
SELECT COUNT(*) AS churned
FROM customers
WHERE churn_date IS NOT NULL
  AND churn_date BETWEEN '2025-07-01' AND '2025-09-30'`,
  columns: ["churned"],
  rows: [[14]],
  rowCount: 1,
  readOnly: true,
  ms: 42,
};

const CODE_RESULT: CodeResult = {
  language: "python",
  source: `from decimal import Decimal

q3_2025 = 14
year_2024 = 10
total_customers = 140

rate = Decimal(q3_2025) / Decimal(total_customers) * 100
print(f"Q3 2025 churn rate: {rate:.1f}%")
print(f"Q3 2025 ({q3_2025}) vs all of 2024 ({year_2024}): "
      f"{'worse' if q3_2025 > year_2024 else 'better'}")`,
  stdout: `Q3 2025 churn rate: 10.0%
Q3 2025 (14) vs all of 2024 (10): worse`,
  chart: {
    kind: "bar",
    data: [
      { label: "Q1 25", value: 3 },
      { label: "Q2 25", value: 4 },
      { label: "Q3 25", value: 14 },
      { label: "Q4 25", value: 7 },
    ],
  },
  ms: 380,
};

const ANSWER =
  "In Q3 2025, 14 customers churned — 10.0% of the customer base, and more than the 10 lost in the whole of 2024. The largest single cause was the June 2025 forecast-accuracy regression: a change to the demand model's seasonality handling raised mean absolute percentage error from about 11% to about 19% for five weeks, hitting Retail accounts hardest. Because forecasting is a trust product, most affected accounts cancelled about nine weeks later, which is why a Q2 defect landed in Q3.";

/**
 * The canonical run: supervisor → data → retriever → code → critic (rejects)
 * → supervisor → critic (approves).
 *
 * The rejection is deliberate. The revision branch is one of the hardest
 * states to design and the easiest to forget, so the default fixture exercises
 * it rather than showing a clean happy path.
 */
export const RECORDED_RUN: Timed[] = [
  { after: 220, event: { type: "plan", next: "data" } },
  { after: 120, event: { type: "step_start", agent: "data", step: 1 } },
  { after: 900, event: { type: "evidence", agent: "data", payload: SQL_RESULT } },
  { after: 260, event: { type: "step_end", agent: "data", ms: 1180, tokens: 412 } },

  { after: 180, event: { type: "plan", next: "retriever" } },
  { after: 120, event: { type: "step_start", agent: "retriever", step: 2 } },
  { after: 760, event: { type: "evidence", agent: "retriever", payload: CHUNKS } },
  { after: 200, event: { type: "step_end", agent: "retriever", ms: 1080, tokens: 96 } },

  { after: 180, event: { type: "plan", next: "code" } },
  { after: 120, event: { type: "step_start", agent: "code", step: 3 } },
  { after: 1100, event: { type: "evidence", agent: "code", payload: CODE_RESULT } },
  { after: 240, event: { type: "step_end", agent: "code", ms: 1460, tokens: 288 } },

  { after: 200, event: { type: "plan", next: "finish" } },
  { after: 140, event: { type: "step_start", agent: "supervisor", step: 4 } },
  { after: 520, event: { type: "step_end", agent: "supervisor", ms: 660, tokens: 174 } },

  // ── critic rejects: the revision branch ──────────────────────────────
  { after: 260, event: { type: "step_start", agent: "critic", step: 5 } },
  { after: 900, event: { type: "step_end", agent: "critic", ms: 1160, tokens: 340 } },
  {
    after: 120,
    event: {
      type: "critic",
      ok: false,
      reason: "the churn rate was stated without the total it was drawn from",
      revision: 1,
    },
  },

  // ── revision 2 ───────────────────────────────────────────────────────
  { after: 380, event: { type: "plan", next: "finish" } },
  { after: 140, event: { type: "step_start", agent: "supervisor", step: 6 } },
  { after: 640, event: { type: "step_end", agent: "supervisor", ms: 780, tokens: 210 } },

  { after: 220, event: { type: "step_start", agent: "critic", step: 7 } },
  { after: 980, event: { type: "step_end", agent: "critic", ms: 1240, tokens: 356 } },
  { after: 120, event: { type: "critic", ok: true, reason: "every figure matches the query", revision: 2 } },

  {
    after: 200,
    event: {
      type: "answer",
      text: ANSWER,
      sources: [
        { id: 1, kind: "sql", title: "company.db", ref: "SELECT COUNT(*) FROM customers …" },
        { id: 2, kind: "document", title: "Q3 2025 Business Review", ref: "02_q3_2025_business_review.md" },
        { id: 3, kind: "document", title: "Churn Postmortem 2025", ref: "05_churn_postmortem_2025.md" },
        { id: 4, kind: "code", title: "Sandboxed Python", ref: "churn_rate.py" },
      ],
    },
  },
];

export const MOCK_QUESTION =
  "How many customers churned in Q3 2025, and why did they leave?";

export const MOCK_SUMMARY = {
  agents: 4,
  steps: 7,
  revisions: 1,
  seconds: 12.4,
  tokens: 8210,
};

export interface ReplayOptions {
  /** Multiply every gap. <1 is faster — the landing hero uses 0.55. */
  speed?: number;
  signal?: AbortSignal;
}

/**
 * Replay the recorded run as an async iterable, so a component consumes it with
 * exactly the same `for await` loop it uses for real SSE.
 */
export async function* replay(
  events: Timed[] = RECORDED_RUN,
  { speed = 1, signal }: ReplayOptions = {},
): AsyncGenerator<AgentEvent> {
  for (const { after, event } of events) {
    if (signal?.aborted) return;
    await new Promise<void>((resolve) => {
      const id = setTimeout(resolve, Math.max(0, after * speed));
      signal?.addEventListener("abort", () => {
        clearTimeout(id);
        resolve();
      }, { once: true });
    });
    if (signal?.aborted) return;
    yield event;
  }
}

/** Total wall-clock duration of the recording, for loop scheduling. */
export function replayDuration(events: Timed[] = RECORDED_RUN, speed = 1): number {
  return events.reduce((total, e) => total + e.after * speed, 0);
}

export { CHUNKS as MOCK_CHUNKS, SQL_RESULT as MOCK_SQL, CODE_RESULT as MOCK_CODE };
