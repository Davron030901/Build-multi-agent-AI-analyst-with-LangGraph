"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

/**
 * Dense horizontally, breathing vertically — the brief's rhythm for data.
 *
 * Numeric columns are right-aligned with tabular figures, because a SQL result
 * that does not align its digits is harder to read than the raw output it
 * replaced.
 */

export function Table({
  className,
  containerClassName,
  ...props
}: React.TableHTMLAttributes<HTMLTableElement> & { containerClassName?: string }) {
  return (
    // Wide tables scroll inside their own container; the page never does.
    <div
      className={cn(
        "w-full overflow-x-auto rounded-[var(--r-panel)] border border-[var(--line)]",
        containerClassName,
      )}
    >
      <table
        className={cn("w-full border-collapse text-[13px]", className)}
        {...props}
      />
    </div>
  );
}

export const THead = ({ className, ...props }: React.HTMLAttributes<HTMLTableSectionElement>) => (
  <thead className={cn("bg-[var(--surface-2)]", className)} {...props} />
);

export const TBody = (props: React.HTMLAttributes<HTMLTableSectionElement>) => <tbody {...props} />;

export const TR = ({ className, ...props }: React.HTMLAttributes<HTMLTableRowElement>) => (
  <tr
    className={cn(
      "border-b border-[var(--line)] last:border-0",
      "transition-colors duration-[var(--t-hover)] hover:bg-[var(--surface-2)]",
      className,
    )}
    {...props}
  />
);

export const TH = ({
  className,
  numeric,
  ...props
}: React.ThHTMLAttributes<HTMLTableCellElement> & { numeric?: boolean }) => (
  <th
    scope="col"
    className={cn(
      "px-3 py-2 text-left font-medium",
      "text-[11px] uppercase tracking-[0.08em] text-[var(--text-faint-aa)]",
      numeric && "text-right",
      className,
    )}
    {...props}
  />
);

export const TD = ({
  className,
  numeric,
  ...props
}: React.TdHTMLAttributes<HTMLTableCellElement> & { numeric?: boolean }) => (
  <td
    className={cn(
      "px-3 py-2 align-top text-[var(--text)]",
      numeric && "tabular text-right",
      className,
    )}
    {...props}
  />
);
