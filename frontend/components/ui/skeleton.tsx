"use client";

import { cn } from "@/lib/utils";

/**
 * Skeletons are shaped like the content they replace, and are sized in the
 * same units, so nothing shifts when the real content arrives. Zero layout
 * shift while streaming is a hard requirement, and the shape is how it is met.
 */

export function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      aria-hidden
      className={cn(
        "rounded-[var(--r-control)] bg-[var(--surface-2)]",
        "motion-safe:bg-[linear-gradient(90deg,var(--surface-2)_0%,color-mix(in_oklab,var(--supervisor)_9%,var(--surface-2))_50%,var(--surface-2)_100%)]",
        "motion-safe:bg-[length:180%_100%] motion-safe:animate-[shimmer_1.9s_var(--ease)_infinite]",
        className,
      )}
      {...props}
    />
  );
}

/** Placeholder for a paragraph of answer text. */
export function SkeletonParagraph({ lines = 3 }: { lines?: number }) {
  return (
    <div className="flex flex-col gap-2" aria-hidden>
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton
          key={i}
          className="h-[15px]"
          // A ragged last line reads as text rather than as a loading bar.
          style={{ width: i === lines - 1 ? "62%" : "100%" }}
        />
      ))}
    </div>
  );
}

/** Placeholder for one lamp on the filament. */
export function SkeletonLamp() {
  return (
    <div className="flex items-start gap-3" aria-hidden>
      <Skeleton className="mt-1 size-[10px] rounded-full" />
      <div className="flex-1 space-y-2">
        <Skeleton className="h-[11px] w-32" />
        <Skeleton className="h-[13px] w-48" />
      </div>
    </div>
  );
}
