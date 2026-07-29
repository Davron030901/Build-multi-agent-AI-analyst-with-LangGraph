"use client";

import * as React from "react";

import { AGENTS, tint } from "@/lib/agents";
import type { AgentName } from "@/lib/types";
import { cn } from "@/lib/utils";

/**
 * The one sanctioned way to show an agent.
 *
 * Every permitted use of an agent hue lives here, so the rule is enforced by
 * the component rather than by reviewer memory: a dot, an icon stroke, a label
 * colour, a 2px rail, or a 12% tint behind an active row. There is no variant
 * that fills a block with an agent colour, and none that mixes two hues.
 */

type Variant = "dot" | "chip" | "rail" | "icon";

export function AgentBadge({
  agent,
  variant = "chip",
  active = false,
  showLabel = true,
  className,
}: {
  agent: AgentName;
  variant?: Variant;
  active?: boolean;
  showLabel?: boolean;
  className?: string;
}) {
  const meta = AGENTS[agent];
  const Icon = meta.icon;

  if (variant === "dot") {
    return (
      <span className={cn("inline-flex items-center gap-2", className)}>
        <Dot agent={agent} active={active} />
        {showLabel && <span className="micro">{meta.code}</span>}
      </span>
    );
  }

  if (variant === "rail") {
    // 2px vertical rail — the filament's building block.
    return (
      <span
        aria-hidden
        className={cn("block w-[2px] rounded-full", className)}
        style={{
          background: meta.hue,
          opacity: active ? 1 : 0.4,
          transition: "opacity var(--t-state) var(--ease)",
        }}
      />
    );
  }

  if (variant === "icon") {
    return (
      <Icon
        aria-hidden
        className={cn("size-4 shrink-0", className)}
        style={{ color: meta.hue, strokeWidth: 1.75 }}
      />
    );
  }

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-[var(--r-pill)] border px-2.5 py-[3px]",
        "text-[11px] font-medium uppercase tracking-[0.08em] transition-colors",
        "duration-[var(--t-state)] ease-[var(--ease)]",
        className,
      )}
      style={{
        color: meta.hue,
        borderColor: `color-mix(in oklab, ${meta.hue} ${active ? 55 : 34}%, transparent)`,
        background: active ? tint(agent) : "transparent",
      }}
    >
      <Icon aria-hidden className="size-3 shrink-0" style={{ strokeWidth: 2 }} />
      {showLabel && meta.code}
    </span>
  );
}

/** An 8–10px lamp. Breathes only while its step is running. */
export function Dot({
  agent,
  active = false,
  size = 10,
}: {
  agent: AgentName;
  active?: boolean;
  size?: number;
}) {
  const meta = AGENTS[agent];
  return (
    <span
      aria-hidden
      className={cn("inline-block shrink-0 rounded-full", active && "breathe")}
      style={{
        width: size,
        height: size,
        background: meta.hue,
        opacity: active ? 1 : 0.55,
        boxShadow: active ? `0 0 12px 2px color-mix(in oklab, ${meta.hue} 45%, transparent)` : undefined,
      }}
    />
  );
}

/** `SUPERVISOR → DATA`, the handoff label used on every lamp. */
export function HandoffLabel({
  from,
  to,
  className,
}: {
  from: AgentName;
  to: AgentName | "finish";
  className?: string;
}) {
  return (
    <span className={cn("micro inline-flex items-center gap-1.5", className)}>
      <span style={{ color: AGENTS[from].hue }}>{AGENTS[from].code}</span>
      <span aria-hidden className="opacity-50">
        →
      </span>
      <span style={{ color: to === "finish" ? "var(--text-muted)" : AGENTS[to].hue }}>
        {to === "finish" ? "FINISH" : AGENTS[to].code}
      </span>
    </span>
  );
}
