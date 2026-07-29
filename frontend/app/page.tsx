import Link from "next/link";

import { AgentBadge } from "@/components/agent-badge";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { AGENT_ORDER } from "@/lib/agents";
import { copy } from "@/lib/copy";

/**
 * Placeholder. The real landing page — whose hero is a live looping replay of
 * the filament answering one question — is stage S2. This exists so `/` is
 * never broken between stages, and links to what is actually built.
 */
export default function Home() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-[900px] flex-col justify-center px-5 py-16 sm:px-8">
      <div className="flex items-start justify-between gap-4">
        <p className="micro">Stage S1 · design system</p>
        <ThemeToggle />
      </div>

      <h1 className="display mt-6 text-[clamp(30px,7vw,46px)]">{copy.app.name}</h1>
      <p className="measure mt-3 text-[18px] text-[var(--text-muted)]">{copy.app.tagline}</p>

      <div className="mt-8 flex flex-wrap gap-2">
        {AGENT_ORDER.map((agent) => (
          <AgentBadge key={agent} agent={agent} />
        ))}
      </div>

      <div className="mt-10 flex flex-wrap gap-3">
        <Button variant="primary" size="lg" asChild>
          <Link href="/styleguide">Open the design system</Link>
        </Button>
        <Button variant="secondary" size="lg" asChild>
          <Link href="/classic">Open the working console</Link>
        </Button>
      </div>

      <p className="measure mt-8 text-[13px] text-[var(--text-muted)]">
        The console at <code className="code">/classic</code> is the shipped, working build — it
        streams live agent steps from the FastAPI backend. The lamplit interface replaces it in
        stages S2 to S6.
      </p>
    </main>
  );
}
