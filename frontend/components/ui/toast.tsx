"use client";

import * as ToastPrimitive from "@radix-ui/react-toast";
import { Check, Info, TriangleAlert, X } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/utils";

export const ToastProvider = ToastPrimitive.Provider;

export const ToastViewport = React.forwardRef<
  React.ComponentRef<typeof ToastPrimitive.Viewport>,
  React.ComponentPropsWithoutRef<typeof ToastPrimitive.Viewport>
>(({ className, ...props }, ref) => (
  <ToastPrimitive.Viewport
    ref={ref}
    className={cn(
      "fixed z-[60] flex max-h-screen w-full flex-col gap-2 p-4 outline-none",
      // Bottom-docked on phones so it never covers the composer's send button;
      // bottom-right on desktop.
      "bottom-0 left-0 right-0 sm:left-auto sm:max-w-sm",
      "pb-[max(1rem,env(safe-area-inset-bottom))]",
      className,
    )}
    {...props}
  />
));
ToastViewport.displayName = "ToastViewport";

type Tone = "info" | "success" | "error";

const TONE: Record<Tone, { hue: string; text: string; icon: React.ElementType }> = {
  info: { hue: "var(--supervisor)", text: "var(--text)", icon: Info },
  success: { hue: "var(--ok)", text: "var(--ok-text)", icon: Check },
  error: { hue: "var(--error)", text: "var(--error-text)", icon: TriangleAlert },
};

export const Toast = React.forwardRef<
  React.ComponentRef<typeof ToastPrimitive.Root>,
  React.ComponentPropsWithoutRef<typeof ToastPrimitive.Root> & {
    tone?: Tone;
    title: string;
    body?: string;
  }
>(({ className, tone = "info", title, body, ...props }, ref) => {
  const t = TONE[tone];
  const Icon = t.icon;

  return (
    <ToastPrimitive.Root
      ref={ref}
      className={cn(
        "relative flex items-start gap-3 overflow-hidden rounded-[var(--r-panel)]",
        "border border-[var(--line)] bg-[var(--surface)] p-3.5 pl-4 shadow-[var(--shadow)]",
        "data-[state=open]:animate-in data-[state=open]:slide-in-from-bottom-2",
        "data-[state=closed]:animate-out data-[state=closed]:fade-out-80",
        className,
      )}
      {...props}
    >
      {/* 2px rail, the same device as the filament and the active tab */}
      <span aria-hidden className="absolute inset-y-0 left-0 w-[2px]" style={{ background: t.hue }} />
      <Icon aria-hidden className="mt-0.5 size-4 shrink-0" style={{ color: t.hue }} />
      <div className="min-w-0 flex-1">
        <ToastPrimitive.Title className="text-[14px] font-medium" style={{ color: t.text }}>
          {title}
        </ToastPrimitive.Title>
        {body && (
          <ToastPrimitive.Description className="mt-0.5 text-[13px] text-[var(--text-muted)]">
            {body}
          </ToastPrimitive.Description>
        )}
      </div>
      <ToastPrimitive.Close
        className="-mr-1 -mt-1 grid size-7 shrink-0 place-items-center rounded-[var(--r-control)] text-[var(--text-muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]"
        aria-label="Dismiss"
      >
        <X aria-hidden className="size-3.5" />
      </ToastPrimitive.Close>
    </ToastPrimitive.Root>
  );
});
Toast.displayName = "Toast";
