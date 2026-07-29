/**
 * WCAG 2.1 contrast, computed from the tokens actually in the DOM.
 *
 * The styleguide reads resolved computed values rather than a hardcoded table,
 * so the audit can never drift from the palette. If someone edits a token and
 * breaks AA, /styleguide says so on the next render.
 */

export type WcagLevel = "AAA" | "AA" | "AA-large" | "fail";

function srgbToLinear(channel: number): number {
  const c = channel / 255;
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

export function parseColor(input: string): [number, number, number] | null {
  const value = input.trim();

  const hex = value.match(/^#?([0-9a-f]{3}|[0-9a-f]{6})$/i);
  if (hex) {
    let h = hex[1];
    if (h.length === 3) h = h.split("").map((c) => c + c).join("");
    return [
      parseInt(h.slice(0, 2), 16),
      parseInt(h.slice(2, 4), 16),
      parseInt(h.slice(4, 6), 16),
    ];
  }

  const rgb = value.match(/rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)/i);
  if (rgb) {
    return [Number(rgb[1]), Number(rgb[2]), Number(rgb[3])];
  }

  return null;
}

export function luminance(color: string): number | null {
  const rgb = parseColor(color);
  if (!rgb) return null;
  const [r, g, b] = rgb.map(srgbToLinear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Contrast ratio, 1..21. Returns null if either colour cannot be parsed. */
export function contrast(fg: string, bg: string): number | null {
  const lf = luminance(fg);
  const lb = luminance(bg);
  if (lf === null || lb === null) return null;
  const [hi, lo] = lf > lb ? [lf, lb] : [lb, lf];
  return (hi + 0.05) / (lo + 0.05);
}

/**
 * Grade a ratio for a given use.
 *
 * `large` is 18.66px bold or 24px+ — the 3:1 threshold.
 * `nonText` covers borders, rails, dots and icon strokes, which WCAG 1.4.11
 * holds to 3:1 rather than 4.5:1. This distinction is what lets the palette
 * keep `--text-faint` and `--error` exactly as briefed for non-text roles
 * while routing readable copy through the AA-safe variants.
 */
export function grade(
  ratio: number | null,
  kind: "text" | "large" | "nonText" = "text",
): WcagLevel {
  if (ratio === null) return "fail";
  if (kind === "nonText" || kind === "large") {
    if (ratio >= 4.5) return "AA";
    return ratio >= 3 ? "AA-large" : "fail";
  }
  if (ratio >= 7) return "AAA";
  if (ratio >= 4.5) return "AA";
  if (ratio >= 3) return "AA-large";
  return "fail";
}

export function passes(
  ratio: number | null,
  kind: "text" | "large" | "nonText" = "text",
): boolean {
  const g = grade(ratio, kind);
  if (kind === "text") return g === "AA" || g === "AAA";
  return g !== "fail";
}

/** Resolve a CSS custom property to its computed value. Browser only. */
export function resolveVar(name: string, el?: Element | null): string {
  if (typeof window === "undefined") return "";
  const target = el ?? document.documentElement;
  return getComputedStyle(target).getPropertyValue(name).trim();
}

export function formatRatio(ratio: number | null): string {
  return ratio === null ? "—" : `${ratio.toFixed(2)}:1`;
}
