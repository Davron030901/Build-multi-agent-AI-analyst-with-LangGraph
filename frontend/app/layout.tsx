import type { Metadata, Viewport } from "next";
import { Fraunces, Instrument_Sans, JetBrains_Mono, Martian_Mono } from "next/font/google";

import { copy } from "@/lib/copy";
import "./globals.css";

/* next/font downloads and self-hosts at build time, emits `font-display: swap`
   and reserves metrics to prevent layout shift — which is why no font is
   loaded from a CDN at runtime.

   Substitution note: the brief asks for General Sans *or* Instrument Sans.
   General Sans ships only via Fontshare, which cannot be self-hosted through
   next/font, so Instrument Sans — the brief's own alternative — is used. */

// Fraunces is variable: `axes` and an explicit `weight` list are mutually
// exclusive in next/font, so weight is left to the variable wght axis and
// driven by `font-variation-settings` in the `.display` class.
const fraunces = Fraunces({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-fraunces",
  axes: ["SOFT", "WONK", "opsz"],
});

const instrument = Instrument_Sans({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-instrument",
  weight: ["400", "500", "600"],
});

const martian = Martian_Mono({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-martian",
  weight: ["400", "500"],
});

const jetbrains = JetBrains_Mono({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-jetbrains",
  weight: ["400", "500"],
});

export const metadata: Metadata = {
  title: copy.app.name,
  description: copy.app.tagline,
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#16110D" },
    { media: "(prefers-color-scheme: light)", color: "#FAF4EA" },
  ],
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover", // so safe-area padding works on notched phones
};

/* Resolves the theme before first paint.

   `styles/tokens.css` declares the light palette in exactly one place, keyed on
   `data-theme="light"` — there is no parallel `prefers-color-scheme` block,
   because maintaining two copies of the same palette let them drift. So this
   script is what turns a system preference into an applied theme, and it must
   run before first paint or the page renders dark and snaps to light.

   An explicit stored choice always wins. Without a stored choice the system
   preference is followed live, including when the user changes it mid-session. */
const THEME_SCRIPT = `
(function(){
  var d = document.documentElement;
  var stored = null;
  try { stored = localStorage.getItem('theme'); } catch (e) {}

  if (stored === 'light' || stored === 'dark') {
    d.setAttribute('data-theme', stored);
    return;
  }

  var mq = window.matchMedia('(prefers-color-scheme: light)');
  d.setAttribute('data-theme', mq.matches ? 'light' : 'dark');

  // Follow the system while the user has expressed no preference of their own.
  mq.addEventListener('change', function (e) {
    try { if (localStorage.getItem('theme')) return; } catch (err) {}
    d.setAttribute('data-theme', e.matches ? 'light' : 'dark');
  });
})();
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${fraunces.variable} ${instrument.variable} ${martian.variable} ${jetbrains.variable}`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
