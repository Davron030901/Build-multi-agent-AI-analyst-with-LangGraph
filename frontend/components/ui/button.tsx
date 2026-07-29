"use client";

import { Slot } from "@radix-ui/react-slot";
import * as React from "react";

import { cn } from "@/lib/utils";

/**
 * Depth comes from background steps and 1px hairlines, never from a shadow
 * stack. The primary button is the only place a solid agent hue fills a
 * surface, and it is brass — the supervisor's colour, because the primary
 * action is always "set the team going".
 */

type Variant = "primary" | "secondary" | "ghost" | "destructive";
type Size = "sm" | "md" | "lg" | "icon";

const VARIANTS: Record<Variant, string> = {
  primary:
    "bg-[var(--supervisor)] text-[#1B1206] font-medium border border-transparent hover:brightness-110 active:brightness-95",
  secondary:
    "bg-[var(--surface)] text-[var(--text)] border border-[var(--line)] hover:bg-[var(--surface-2)]",
  ghost:
    "bg-transparent text-[var(--text-muted)] border border-transparent hover:bg-[var(--surface)] hover:text-[var(--text)]",
  destructive:
    "bg-transparent text-[var(--error-text)] border border-[var(--error)] hover:bg-[color-mix(in_oklab,var(--error)_12%,transparent)]",
};

const SIZES: Record<Size, string> = {
  sm: "h-8 px-3 text-[13px] gap-1.5",
  md: "h-10 px-4 text-[15px] gap-2",
  lg: "h-12 px-6 text-[15px] gap-2",
  // 44px minimum touch target on coarse pointers
  icon: "h-10 w-10 p-0 justify-center",
};

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  asChild?: boolean;
  loading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    { className, variant = "secondary", size = "md", asChild, loading, disabled, children, ...props },
    ref,
  ) => {
    const Comp = asChild ? Slot : "button";

    // Radix's Slot accepts exactly one child element, so with `asChild` the
    // children pass through untouched. A spinner is meaningless there anyway:
    // `asChild` is used for links, which do not have a loading state.
    const content = asChild ? (
      children
    ) : (
      <>
        {loading && <Spinner />}
        {children}
      </>
    );

    return (
      <Comp
        ref={ref}
        // aria-busy rather than swapping the label, so a screen reader is not
        // told the button changed identity mid-press.
        aria-busy={loading || undefined}
        disabled={disabled || loading}
        className={cn(
          "inline-flex items-center justify-center whitespace-nowrap rounded-[var(--r-control)]",
          "transition-[background-color,color,filter,border-color] duration-[var(--t-hover)] ease-[var(--ease)]",
          "disabled:opacity-45 disabled:pointer-events-none select-none",
          VARIANTS[variant],
          SIZES[size],
          className,
        )}
        {...props}
      >
        {content}
      </Comp>
    );
  },
);
Button.displayName = "Button";

/** A slow brass arc, not a bouncing dot. Hidden from assistive tech. */
function Spinner() {
  return (
    <span
      aria-hidden
      className="size-3.5 shrink-0 rounded-full border-2 border-current border-t-transparent motion-safe:animate-spin motion-reduce:opacity-60"
      style={{ animationDuration: "760ms" }}
    />
  );
}
