"use client";

import * as React from "react";

import { contrast, formatRatio, grade, resolveVar, type WcagLevel } from "@/lib/contrast";
import { cn } from "@/lib/utils";

/**
 * Reads the resolved value of a token from the live DOM and grades it, so the
 * audit follows the palette automatically. Re-measures when the theme changes,
 * because every token has two values.
 */
export function useToken(name: string): string {
  const [value, setValue] = React.useState("");

  React.useEffect(() => {
    const read = () => setValue(resolveVar(name));
    read();

    const observer = new MutationObserver(read);
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });

    const media = window.matchMedia("(prefers-color-scheme: light)");
    media.addEventListener("change", read);

    return () => {
      observer.disconnect();
      media.removeEventListener("change", read);
    };
  }, [name]);

  return value;
}

const LEVEL_STYLE: Record<WcagLevel, { label: string; hue: string }> = {
  AAA: { label: "AAA", hue: "var(--ok)" },
  AA: { label: "AA", hue: "var(--ok)" },
  "AA-large": { label: "AA large", hue: "var(--warn)" },
  fail: { label: "fail", hue: "var(--error)" },
};

/** Non-text use clears WCAG 1.4.11 at 3:1, so say that rather than "AA large". */
function labelFor(level: WcagLevel, kind: "text" | "large" | "nonText"): string {
  if (kind === "nonText" && level === "AA-large") return "AA non-text";
  return LEVEL_STYLE[level].label;
}

export function Swatch({
  token,
  name,
  role,
  against = "--canvas",
  kind = "text",
}: {
  token: string;
  name: string;
  role: string;
  against?: string;
  kind?: "text" | "large" | "nonText";
}) {
  const fg = useToken(token);
  const bg = useToken(against);
  const ratio = fg && bg ? contrast(fg, bg) : null;
  const level = grade(ratio, kind);
  const style = LEVEL_STYLE[level];

  return (
    // `min-w-0` on the card, not just the inner column: this is a grid item,
    // and a grid item's automatic minimum is its min-content width. The role
    // text uses `truncate` (white-space: nowrap), so its min-content width is
    // the whole un-wrapped string — which forces the column ~200px past a
    // 360px viewport unless the item is allowed to shrink below it.
    <div className="flex min-w-0 items-center gap-3 rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-3">
      <span
        aria-hidden
        className="size-10 shrink-0 rounded-[var(--r-control)] border border-[var(--line)]"
        style={{ background: `var(${token})` }}
      />
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-2">
          <span className="truncate text-[14px] font-medium">{name}</span>
          <span className="micro shrink-0 normal-case tracking-normal">{fg || "…"}</span>
        </div>
        <div className="mt-0.5 flex items-center justify-between gap-2">
          <span className="truncate text-[13px] text-[var(--text-muted)]">{role}</span>
          <span className="flex shrink-0 items-center gap-1.5">
            <span className="tabular text-[11px] text-[var(--text-muted)]">
              {formatRatio(ratio)}
            </span>
            <span
              className="rounded-[var(--r-pill)] px-1.5 py-px text-[10px] font-semibold uppercase tracking-[0.06em]"
              style={{
                color: style.hue,
                background: `color-mix(in oklab, ${style.hue} 14%, transparent)`,
              }}
            >
              {labelFor(level, kind)}
            </span>
          </span>
        </div>
      </div>
    </div>
  );
}

/** A plain surface chip — no contrast claim, because it carries no text. */
export function SurfaceSwatch({ token, name, role }: { token: string; name: string; role: string }) {
  const value = useToken(token);
  return (
    // `min-w-0` on the card, not just the inner column: this is a grid item,
    // and a grid item's automatic minimum is its min-content width. The role
    // text uses `truncate` (white-space: nowrap), so its min-content width is
    // the whole un-wrapped string — which forces the column ~200px past a
    // 360px viewport unless the item is allowed to shrink below it.
    <div className="flex min-w-0 items-center gap-3 rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-3">
      <span
        aria-hidden
        className="size-10 shrink-0 rounded-[var(--r-control)] border border-[var(--line)]"
        style={{ background: `var(${token})` }}
      />
      <div className="min-w-0 flex-1">
        <div className="truncate text-[14px] font-medium">{name}</div>
        <div className="truncate text-[13px] text-[var(--text-muted)]">{role}</div>
      </div>
      <span className="micro shrink-0 normal-case tracking-normal">{value || "…"}</span>
    </div>
  );
}

export function Section({
  title,
  note,
  children,
  className,
}: {
  title: string;
  note?: string;
  children: React.ReactNode;
  className?: string;
}) {
  const id = title.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  return (
    // `min-w-0` is load-bearing: as a flex item this section defaults to
    // min-width:auto, which refuses to shrink below its widest child and pushes
    // the whole page into horizontal scroll on a phone. Without it, an inner
    // `overflow-x-auto` container never engages.
    <section
      id={id}
      className={cn("min-w-0 scroll-mt-20 border-t border-[var(--line)] pt-10", className)}
    >
      <div className="mb-5">
        <h2 className="micro">{title}</h2>
        {note && <p className="mt-2 max-w-[62ch] text-[14px] text-[var(--text-muted)]">{note}</p>}
      </div>
      {children}
    </section>
  );
}
