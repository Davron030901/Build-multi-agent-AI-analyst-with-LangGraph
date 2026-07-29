"use client";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/utils";

/**
 * Dialog and Sheet share one implementation because they are the same
 * component at different breakpoints: on a phone the evidence panel is a
 * bottom sheet with a drag handle, on a desktop it is a centred dialog.
 */

export const Dialog = DialogPrimitive.Root;
export const DialogTrigger = DialogPrimitive.Trigger;
export const DialogClose = DialogPrimitive.Close;

const Overlay = React.forwardRef<
  React.ComponentRef<typeof DialogPrimitive.Overlay>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Overlay>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Overlay
    ref={ref}
    className={cn(
      "fixed inset-0 z-50 bg-[rgba(10,6,3,.62)] backdrop-blur-[2px]",
      "data-[state=open]:animate-in data-[state=open]:fade-in-0",
      "data-[state=closed]:animate-out data-[state=closed]:fade-out-0",
      className,
    )}
    {...props}
  />
));
Overlay.displayName = "DialogOverlay";

export const DialogContent = React.forwardRef<
  React.ComponentRef<typeof DialogPrimitive.Content>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Content> & {
    /** "sheet" docks to the bottom edge — the mobile evidence panel. */
    variant?: "dialog" | "sheet";
    title: string;
    description?: string;
  }
>(({ className, children, variant = "dialog", title, description, ...props }, ref) => (
  <DialogPrimitive.Portal>
    <Overlay />
    <DialogPrimitive.Content
      ref={ref}
      className={cn(
        "fixed z-50 border border-[var(--line)] bg-[var(--surface)] text-[var(--text)]",
        "shadow-[var(--shadow)] outline-none",
        variant === "dialog"
          ? "left-1/2 top-1/2 w-[calc(100vw-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-[var(--r-panel)] p-5"
          : // Sheet: full-width, bottom-docked, safe-area aware.
            "inset-x-0 bottom-0 max-h-[85dvh] overflow-y-auto rounded-t-[16px] p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]",
        className,
      )}
      {...props}
    >
      {variant === "sheet" && (
        <div
          aria-hidden
          className="mx-auto mb-4 h-1 w-10 rounded-full bg-[var(--line)]"
        />
      )}

      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <DialogPrimitive.Title className="display text-[22px]">{title}</DialogPrimitive.Title>
          {description && (
            <DialogPrimitive.Description className="mt-1 text-[13px] text-[var(--text-muted)]">
              {description}
            </DialogPrimitive.Description>
          )}
        </div>
        <DialogPrimitive.Close
          className={cn(
            "-mr-1 -mt-1 grid size-9 shrink-0 place-items-center rounded-[var(--r-control)]",
            "text-[var(--text-muted)] transition-colors hover:bg-[var(--surface-2)] hover:text-[var(--text)]",
          )}
        >
          <X aria-hidden className="size-4" />
          <span className="sr-only">Close</span>
        </DialogPrimitive.Close>
      </div>

      {children}
    </DialogPrimitive.Content>
  </DialogPrimitive.Portal>
));
DialogContent.displayName = "DialogContent";
