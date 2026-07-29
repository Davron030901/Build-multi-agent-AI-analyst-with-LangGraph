"use client";

import { Check, CircleDashed, RotateCcw, TriangleAlert } from "lucide-react";
import * as React from "react";

import { copy } from "@/lib/copy";
import { cn } from "@/lib/utils";

/**
 * Status pills — the only place a 999px radius is allowed.
 *
 * Every pill pairs its hue with an icon shape and a word, so meaning survives
 * a monochrome screen or a red/green colour deficiency. That pairing is the
 * rule, not a nicety: colour alone never carries state here.
 */

export type Status = "idle" | "running" | "approved" | "revising" | "failed";

const STATUS: Record<
  Status,
  { label: string; hue: string; text: string; icon: React.ElementType }
> = {
  idle: {
    label: copy.status.idle,
    hue: "var(--text-faint)",
    text: "var(--text-muted)",
    icon: CircleDashed,
  },
  running: {
    label: copy.status.running,
    hue: "var(--supervisor)",
    text: "var(--supervisor)",
    icon: CircleDashed,
  },
  approved: {
    label: copy.status.approved,
    hue: "var(--ok)",
    text: "var(--ok-text)",
    icon: Check,
  },
  revising: {
    label: copy.status.revising,
    hue: "var(--warn)",
    text: "var(--warn)",
    icon: RotateCcw,
  },
  failed: {
    label: copy.status.failed,
    hue: "var(--error)",
    text: "var(--error-text)",
    icon: TriangleAlert,
  },
};

export function StatusPill({
  status,
  label,
  className,
}: {
  status: Status;
  label?: string;
  className?: string;
}) {
  const s = STATUS[status];
  const Icon = s.icon;

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-[var(--r-pill)] border px-2.5 py-[3px]",
        "text-[11px] font-medium uppercase tracking-[0.08em]",
        className,
      )}
      style={{
        color: s.text,
        borderColor: `color-mix(in oklab, ${s.hue} 40%, transparent)`,
        background: `color-mix(in oklab, ${s.hue} 12%, transparent)`,
      }}
    >
      <Icon
        aria-hidden
        className={cn("size-3 shrink-0", status === "running" && "motion-safe:animate-spin")}
        style={status === "running" ? { animationDuration: "1.6s" } : undefined}
      />
      {label ?? s.label}
    </span>
  );
}

/** A neutral, non-status chip — counts, filters, metadata. */
export function Chip({
  children,
  className,
  ...props
}: React.HTMLAttributes<HTMLSpanElement>) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-[var(--r-pill)] border border-[var(--line)]",
        "bg-[var(--surface)] px-2.5 py-[3px] text-[11px] text-[var(--text-muted)]",
        className,
      )}
      {...props}
    >
      {children}
    </span>
  );
}
