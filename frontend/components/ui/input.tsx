"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

const base =
  "w-full rounded-[var(--r-control)] border border-[var(--line)] bg-[var(--surface)] " +
  "px-3 py-2 text-[15px] text-[var(--text)] placeholder:text-[var(--text-faint-aa)] " +
  "transition-colors duration-[var(--t-hover)] ease-[var(--ease)] " +
  "hover:border-[color-mix(in_oklab,var(--supervisor)_30%,var(--line))] " +
  "disabled:opacity-50 disabled:cursor-not-allowed " +
  "aria-[invalid=true]:border-[var(--error)]";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input ref={ref} className={cn(base, className)} {...props} />
));
Input.displayName = "Input";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea ref={ref} className={cn(base, "resize-none leading-[1.6]", className)} {...props} />
));
Textarea.displayName = "Textarea";

/** Label + control + hint/error, wired with aria so the hint is announced. */
export function Field({
  label,
  hint,
  error,
  htmlFor,
  children,
  className,
}: {
  label: string;
  hint?: string;
  error?: string;
  htmlFor: string;
  children: React.ReactNode;
  className?: string;
}) {
  const describedBy = error ? `${htmlFor}-error` : hint ? `${htmlFor}-hint` : undefined;

  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label htmlFor={htmlFor} className="text-[13px] font-medium text-[var(--text)]">
        {label}
      </label>
      {React.isValidElement(children)
        ? React.cloneElement(children as React.ReactElement<Record<string, unknown>>, {
            id: htmlFor,
            "aria-describedby": describedBy,
            "aria-invalid": error ? true : undefined,
          })
        : children}
      {error ? (
        <p id={`${htmlFor}-error`} className="text-[13px] text-[var(--error-text)]">
          {error}
        </p>
      ) : hint ? (
        <p id={`${htmlFor}-hint`} className="text-[13px] text-[var(--text-muted)]">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
