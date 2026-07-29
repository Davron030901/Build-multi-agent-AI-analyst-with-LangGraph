"use client";

import { Moon, Sun } from "lucide-react";
import * as React from "react";

import { copy } from "@/lib/copy";
import { Button } from "@/components/ui/button";

type Theme = "light" | "dark";

/**
 * Persists an explicit choice and applies it via `data-theme`, which outranks
 * `prefers-color-scheme` in the token file. The pre-paint script in the root
 * layout applies the stored value before first render, so this component never
 * causes a flash — it only handles the change.
 */
export function ThemeToggle({ className }: { className?: string }) {
  const [theme, setTheme] = React.useState<Theme | null>(null);

  React.useEffect(() => {
    const stored = localStorage.getItem("theme");
    if (stored === "light" || stored === "dark") {
      setTheme(stored);
      return;
    }
    setTheme(window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  }, []);

  const toggle = React.useCallback(() => {
    setTheme((current) => {
      const next: Theme = current === "light" ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", next);
      try {
        localStorage.setItem("theme", next);
      } catch {
        /* private mode — the choice just will not persist */
      }
      return next;
    });
  }, []);

  // Render the frame before hydration so no layout shift occurs; only the
  // icon waits for the resolved theme.
  const label = theme === "light" ? copy.theme.toDark : copy.theme.toLight;

  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={toggle}
      className={className}
      aria-label={copy.a11y.themeToggle}
      title={label}
    >
      {theme === null ? (
        <span aria-hidden className="size-4" />
      ) : theme === "light" ? (
        <Moon aria-hidden className="size-4" />
      ) : (
        <Sun aria-hidden className="size-4" />
      )}
    </Button>
  );
}
