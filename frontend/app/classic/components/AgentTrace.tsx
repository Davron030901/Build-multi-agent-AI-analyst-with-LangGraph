"use client";

import type { StepEvent } from "@/lib/types-legacy";

/** Two-letter badge per node, so the trace scans vertically at a glance. */
const BADGES: Record<string, string> = {
  condense: "↻",
  memory: "M",
  supervisor: "SV",
  retriever: "RT",
  web: "WB",
  data: "DB",
  code: "PY",
  generate: "GN",
  critic: "CR",
  aborted: "!",
};

/**
 * The live multi-agent trace: supervisor -> agent -> ... -> critic.
 *
 * This is the component that makes the system legible - without it a
 * multi-agent run is indistinguishable from a single LLM call.
 */
export function AgentTrace({
  steps,
  running,
}: {
  steps: StepEvent[];
  running: boolean;
}) {
  if (steps.length === 0 && !running) return null;

  return (
    <div className="trace">
      <div className="trace-head">
        {running ? <span className="spinner" aria-hidden /> : <span aria-hidden>✓</span>}
        <span>
          Agent trace
          {steps.length > 0 && ` · ${steps.length} step${steps.length === 1 ? "" : "s"}`}
        </span>
      </div>
      <div className="trace-body">
        {steps.map((step, index) => (
          <div className="step" key={`${step.node}-${index}`}>
            <div className={`step-icon ${step.node}`} aria-hidden>
              {BADGES[step.node] ?? "··"}
            </div>
            <div>
              <div className="step-title">{step.title}</div>
              <div className="step-label">{step.label}</div>
              {step.detail && (
                <div className="step-detail">{truncate(step.detail, 900)}</div>
              )}
            </div>
          </div>
        ))}
        {running && steps.length === 0 && (
          <div className="step">
            <div className="step-icon" aria-hidden>
              ··
            </div>
            <div className="step-title">Starting the agent team…</div>
          </div>
        )}
      </div>
    </div>
  );
}

function truncate(text: string, max: number): string {
  return text.length <= max ? text : `${text.slice(0, max)}\n… (truncated)`;
}
