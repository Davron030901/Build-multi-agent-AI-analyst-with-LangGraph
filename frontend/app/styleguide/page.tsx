"use client";

import * as React from "react";

import { AgentBadge, Dot, HandoffLabel } from "@/components/agent-badge";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Chip, StatusPill } from "@/components/ui/pill";
import { Skeleton, SkeletonLamp, SkeletonParagraph } from "@/components/ui/skeleton";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Toast, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { Hint, TooltipProvider } from "@/components/ui/tooltip";
import { AGENT_ORDER, AGENTS } from "@/lib/agents";
import { MOCK_SQL } from "@/lib/mock-stream";
import { copy } from "@/lib/copy";

import { Section, Swatch, SurfaceSwatch } from "./swatch";

export default function StyleguidePage() {
  return (
    <TooltipProvider delayDuration={200}>
      <ToastProvider swipeDirection="right">
        <main className="mx-auto max-w-[1100px] px-5 pb-24 pt-10 sm:px-8">
          <Header />

          <div className="flex flex-col gap-14">
            <DesignNote />
            <Palette />
            <Typography />
            <Agents />
            <Buttons />
            <Inputs />
            <Statuses />
            <Surfaces />
            <DataDisplay />
            <Loading />
            <Motion />
          </div>
        </main>
        <ToastViewport />
      </ToastProvider>
    </TooltipProvider>
  );
}

/* ── header ──────────────────────────────────────────────────────────── */

function Header() {
  return (
    <header className="mb-12 flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="micro">Design system · S1</p>
        <h1 className="display mt-2 text-[clamp(30px,7vw,46px)]">Lamplit workshop</h1>
        <p className="mt-2 max-w-[58ch] text-[var(--text-muted)]">{copy.app.tagline}</p>
      </div>
      <div className="flex items-center gap-2">
        <Chip>Both themes audited</Chip>
        <ThemeToggle />
      </div>
    </header>
  );
}

function DesignNote() {
  return (
    <section className="rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-5 lamp-glow">
      <h2 className="micro mb-3">Design note</h2>
      <div className="measure space-y-3 text-[14px] text-[var(--text-muted)]">
        <p>
          <strong className="text-[var(--text)]">Palette.</strong> The room is lit, not painted.
          The canvas is espresso with red in it, so every neutral above it reads warm without
          tinting the text. Agent hues are pigments from one workshop, held at similar chroma so
          six colours coexist without competing. The critic&rsquo;s iris is the only cool hue: the
          verifier is the cold eye in a warm room.
        </p>
        <p>
          <strong className="text-[var(--text)]">Type.</strong> Fraunces carries the human voice,
          used once per viewport so it stays an event. Instrument Sans does the reading. Martian
          Mono handles machine facts; its width makes numbers scannable in a column.
        </p>
        <p>
          <strong className="text-[var(--text)]">Risk.</strong> Structure is 1px hairlines and
          background steps, with a single amber glow as the only effect. If the glow fails, the UI
          reads flat rather than lamplit &mdash; there is no shadow stack to fall back on.
        </p>
      </div>
    </section>
  );
}

/* ── palette ─────────────────────────────────────────────────────────── */

function Palette() {
  return (
    <Section
      title="Palette"
      note="Ratios are computed live from the resolved tokens, so this audit follows the palette rather than a stale table. Switch the theme above and every number re-measures."
    >
      <h3 className="micro mb-3 text-[var(--text-muted)]">Surfaces</h3>
      <div className="mb-8 grid gap-2 sm:grid-cols-2">
        <SurfaceSwatch token="--canvas" name="Canvas" role="Page ground" />
        <SurfaceSwatch token="--surface" name="Surface" role="Cards, panels" />
        <SurfaceSwatch token="--surface-2" name="Surface 2" role="Raised, hover" />
        <SurfaceSwatch token="--line" name="Line" role="1px hairline structure" />
      </div>

      <h3 className="micro mb-3 text-[var(--text-muted)]">Text on canvas</h3>
      <div className="mb-8 grid gap-2 sm:grid-cols-2">
        <Swatch token="--text" name="Text" role="Body and headings" />
        <Swatch token="--text-muted" name="Text muted" role="Secondary copy" />
        <Swatch
          token="--text-faint"
          name="Text faint"
          role="Non-text only — hairlines and dots"
          kind="nonText"
        />
        <Swatch token="--text-faint-aa" name="Text faint AA" role="Micro-labels that carry meaning" />
      </div>

      <div className="mb-8 rounded-[var(--r-panel)] border border-[var(--warn)]/40 bg-[color-mix(in_oklab,var(--warn)_9%,transparent)] p-4">
        <h3 className="mb-2 text-[14px] font-medium">Two tokens fail AA as body text</h3>
        <p className="measure text-[14px] text-[var(--text-muted)]">
          <code className="code">--text-faint</code> measures 3.44:1 and{" "}
          <code className="code">--error</code> 4.20:1 on the dark canvas, against AA&rsquo;s 4.5:1.
          The brief fixes both values and also makes AA non-negotiable, so both are kept exactly as
          specified for their non-text roles &mdash; hairlines, dots, rails, 2px borders, icon
          strokes, where WCAG 1.4.11 applies a 3:1 threshold and both pass &mdash; and{" "}
          <code className="code">--text-faint-aa</code> / <code className="code">--error-text</code>{" "}
          carry the same hue at a legible luminance wherever the colour has to be read.
        </p>
      </div>

      <h3 className="micro mb-3 text-[var(--text-muted)]">Agent hues on canvas</h3>
      <div className="mb-8 grid gap-2 sm:grid-cols-2">
        {AGENT_ORDER.map((name) => (
          <Swatch
            key={name}
            token={`--${name}`}
            name={`${AGENTS[name].label} · ${AGENTS[name].pigment}`}
            role={AGENTS[name].blurb}
          />
        ))}
      </div>

      <h3 className="micro mb-3 text-[var(--text-muted)]">State</h3>
      <div className="grid gap-2 sm:grid-cols-2">
        <Swatch token="--ok-text" name="Approved" role="Critic passed" />
        <Swatch token="--warn" name="Revising" role="Sent back once" />
        <Swatch token="--error-text" name="Failed" role="Error copy" />
        <Swatch token="--error" name="Error (non-text)" role="Rails and borders" kind="nonText" />
      </div>
    </Section>
  );
}

/* ── typography ──────────────────────────────────────────────────────── */

const SCALE = [
  { px: 46, cls: "display text-[clamp(30px,7vw,46px)]", role: "Display · hero, one per viewport" },
  { px: 30, cls: "display text-[clamp(24px,4vw,30px)]", role: "Display · section opener" },
  { px: 22, cls: "display text-[22px]", role: "Display · panel title, the one big number" },
  { px: 18, cls: "text-[18px]", role: "Lead paragraph" },
  { px: 15, cls: "text-[15px]", role: "Body — 1.6 line-height, 68ch measure" },
  { px: 13, cls: "text-[13px]", role: "Secondary, table cells" },
  { px: 11, cls: "micro", role: "Micro-label — Martian Mono, uppercase" },
];

function Typography() {
  return (
    <Section
      title="Typography"
      note="Four faces, each with one job. Fraunces is exposed as a .display class rather than a global font so the one-per-viewport budget is visible in review."
    >
      <div className="mb-8 flex flex-col gap-5">
        {SCALE.map((row) => (
          <div key={row.px} className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
            <span className="micro w-12 shrink-0 tabular">{row.px}px</span>
            <span className={row.cls}>The critic sent this back</span>
            <span className="ml-auto text-[13px] text-[var(--text-muted)]">{row.role}</span>
          </div>
        ))}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <FaceCard
          face="Fraunces"
          role="Display"
          sample="14 customers churned"
          className="display text-[30px]"
        />
        <FaceCard
          face="Instrument Sans"
          role="Body and UI"
          sample="The supervisor routes your question to the specialists it needs, then the critic checks the result."
          className="text-[15px]"
        />
        <FaceCard
          face="Martian Mono"
          role="Micro-labels"
          sample="STEP 03 · DATA · 1.18S · 412 TOKENS"
          className="micro"
        />
        <FaceCard
          face="JetBrains Mono"
          role="Code"
          sample={"SELECT COUNT(*) AS churned\nFROM customers\nWHERE churn_date IS NOT NULL"}
          className="code whitespace-pre text-[var(--text)]"
        />
      </div>
    </Section>
  );
}

function FaceCard({
  face,
  role,
  sample,
  className,
}: {
  face: string;
  role: string;
  sample: string;
  className?: string;
}) {
  return (
    <div className="overflow-hidden rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-4">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <span className="text-[14px] font-medium">{face}</span>
        <span className="micro">{role}</span>
      </div>
      <p className={className}>{sample}</p>
    </div>
  );
}

/* ── agents ──────────────────────────────────────────────────────────── */

function Agents() {
  return (
    <Section
      title="Agent identity"
      note="Colour is data, not decoration. AgentBadge is the only sanctioned way to show an agent, and it exposes exactly the four permitted forms — dot, chip, 2px rail, icon stroke. There is deliberately no filled-block variant."
    >
      <div className="mb-6 overflow-x-auto">
        <div className="flex min-w-max gap-2">
          {AGENT_ORDER.map((name) => (
            <AgentBadge key={name} agent={name} />
          ))}
        </div>
      </div>

      <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {AGENT_ORDER.map((name) => {
          const meta = AGENTS[name];
          return (
            <div
              key={name}
              className="relative overflow-hidden rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-4 pl-5"
            >
              <span
                aria-hidden
                className="absolute inset-y-0 left-0 w-[2px]"
                style={{ background: meta.hue }}
              />
              <div className="mb-2 flex items-center gap-2">
                <Dot agent={name} active />
                <span className="text-[15px] font-medium">{meta.label}</span>
                <span className="micro ml-auto">{meta.pigment}</span>
              </div>
              <p className="text-[13px] text-[var(--text-muted)]">{meta.blurb}</p>
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-4">
        <HandoffLabel from="supervisor" to="data" />
        <HandoffLabel from="data" to="retriever" />
        <HandoffLabel from="retriever" to="code" />
        <HandoffLabel from="supervisor" to="finish" />
      </div>
    </Section>
  );
}

/* ── buttons ─────────────────────────────────────────────────────────── */

function Buttons() {
  return (
    <Section
      title="Buttons"
      note="Primary is brass — the supervisor's hue — because the primary action is always to set the team going. Every state is shown, including the one most often skipped: loading."
    >
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] border-separate border-spacing-y-3">
          <thead>
            <tr>
              <th className="micro text-left">Variant</th>
              <th className="micro text-left">Default</th>
              <th className="micro text-left">Loading</th>
              <th className="micro text-left">Disabled</th>
            </tr>
          </thead>
          <tbody>
            {(["primary", "secondary", "ghost", "destructive"] as const).map((variant) => (
              <tr key={variant}>
                <td className="pr-4 align-middle text-[13px] text-[var(--text-muted)]">{variant}</td>
                <td className="pr-3">
                  <Button variant={variant}>{copy.actions.ask}</Button>
                </td>
                <td className="pr-3">
                  <Button variant={variant} loading>
                    Working
                  </Button>
                </td>
                <td>
                  <Button variant={variant} disabled>
                    {copy.actions.ask}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <Button size="sm">Small</Button>
        <Button size="md">Medium</Button>
        <Button size="lg">Large</Button>
        <Hint label="Tooltips never carry information found nowhere else">
          <Button size="icon" aria-label="Settings">
            <span aria-hidden>⚙</span>
          </Button>
        </Hint>
        <span className="text-[13px] text-[var(--text-muted)]">
          Tab to any control to see the 2px brass focus ring.
        </span>
      </div>
    </Section>
  );
}

/* ── inputs ──────────────────────────────────────────────────────────── */

function Inputs() {
  return (
    <Section title="Inputs" note="Labels are always visible. Hints and errors are wired with aria-describedby, so the help text is announced rather than merely displayed.">
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Question" htmlFor="sg-q" hint={copy.console.hint}>
          <Input placeholder={copy.console.placeholder} />
        </Field>
        <Field
          label="Gemini API key"
          htmlFor="sg-key"
          error="That key was rejected. Check it in Google AI Studio."
        >
          <Input type="password" defaultValue="AIzaSy-not-a-real-key" />
        </Field>
        <Field label="Follow-up" htmlFor="sg-ta" hint="Shift+Enter for a new line" className="sm:col-span-2">
          <Textarea rows={3} defaultValue="And how many in Q4 of that same year?" />
        </Field>
      </div>
    </Section>
  );
}

/* ── statuses ────────────────────────────────────────────────────────── */

function Statuses() {
  return (
    <Section
      title="Status"
      note="Every pill pairs its hue with an icon shape and a word, so meaning survives a monochrome screen or a red/green colour deficiency. Colour alone never carries state."
    >
      <div className="mb-6 flex flex-wrap gap-2">
        <StatusPill status="idle" />
        <StatusPill status="running" />
        <StatusPill status="approved" />
        <StatusPill status="revising" />
        <StatusPill status="failed" />
        <Chip>4 agents · 7 steps · 12.4s</Chip>
        <Chip>{copy.status.readOnly}</Chip>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <ErrorCard
          title={copy.errors.sqlBlocked.title}
          body={copy.errors.sqlBlocked.body}
          action={copy.errors.sqlBlocked.action}
        />
        <ErrorCard
          title={copy.errors.webKeyMissing.title}
          body={copy.errors.webKeyMissing.body}
          action={copy.errors.webKeyMissing.action}
        />
      </div>

      <div className="mt-6 flex flex-col gap-2">
        <Toast title="Answer copied" tone="success" />
        <Toast
          title={copy.errors.codeTimeout.title}
          body={copy.errors.codeTimeout.body}
          tone="error"
        />
      </div>
    </Section>
  );
}

function ErrorCard({ title, body, action }: { title: string; body: string; action: string }) {
  return (
    <div className="relative overflow-hidden rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-4 pl-5">
      <span aria-hidden className="absolute inset-y-0 left-0 w-[2px] bg-[var(--error)]" />
      <h4 className="text-[14px] font-medium text-[var(--error-text)]">{title}</h4>
      <p className="mt-1 text-[13px] text-[var(--text-muted)]">{body}</p>
      <p className="mt-2 text-[13px] text-[var(--text)]">{action}</p>
    </div>
  );
}

/* ── surfaces ────────────────────────────────────────────────────────── */

function Surfaces() {
  return (
    <Section
      title="Surfaces, tabs and dialogs"
      note="Depth comes from background steps and hairlines. One warm-tinted shadow layer at most, and never black."
    >
      <Tabs defaultValue="sources" className="mb-6">
        <TabsList>
          <TabsTrigger value="sources" count={4}>
            {copy.evidence.sources}
          </TabsTrigger>
          <TabsTrigger value="database" count={1}>
            {copy.evidence.database}
          </TabsTrigger>
          <TabsTrigger value="code">{copy.evidence.code}</TabsTrigger>
          <TabsTrigger value="trace">{copy.evidence.trace}</TabsTrigger>
        </TabsList>
        <TabsContent value="sources">
          <p className="text-[14px] text-[var(--text-muted)]">
            Retrieved passages, with the matched sentence highlighted. Built in S5.
          </p>
        </TabsContent>
        <TabsContent value="database">
          <p className="text-[14px] text-[var(--text-muted)]">The generated SQL and its rows.</p>
        </TabsContent>
        <TabsContent value="code">
          <p className="text-[14px] text-[var(--text-muted)]">Python, stdout and the chart.</p>
        </TabsContent>
        <TabsContent value="trace">
          <p className="text-[14px] text-[var(--text-muted)]">Per-step latency, tokens and cost.</p>
        </TabsContent>
      </Tabs>

      <div className="flex flex-wrap gap-3">
        <Dialog>
          <DialogTrigger asChild>
            <Button>Open dialog</Button>
          </DialogTrigger>
          <DialogContent title={copy.setup.title} description={copy.setup.body}>
            <div className="flex flex-col gap-4">
              <Field label={copy.setup.keys.gemini.label} htmlFor="dlg-gemini" hint={copy.setup.keys.gemini.note}>
                <Input type="password" placeholder="AIza…" />
              </Field>
              <Field label={copy.setup.keys.tavily.label} htmlFor="dlg-tavily" hint={copy.setup.keys.tavily.note}>
                <Input type="password" placeholder="tvly-…" />
              </Field>
              <div className="flex justify-end gap-2">
                <Button variant="ghost">{copy.actions.cancel}</Button>
                <Button variant="primary">{copy.actions.save}</Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>

        <Dialog>
          <DialogTrigger asChild>
            <Button variant="secondary">Open bottom sheet</Button>
          </DialogTrigger>
          <DialogContent variant="sheet" title={copy.evidence.database} description="The mobile evidence panel.">
            <SqlPreview />
          </DialogContent>
        </Dialog>
      </div>
    </Section>
  );
}

/* ── data ────────────────────────────────────────────────────────────── */

function SqlPreview() {
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <AgentBadge agent="data" active />
        <StatusPill status="approved" label={copy.status.readOnly} />
        <span className="micro ml-auto">{MOCK_SQL.ms}MS</span>
      </div>
      <pre className="code overflow-x-auto rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--canvas)] p-3 text-[var(--text-muted)]">
        {MOCK_SQL.sql}
      </pre>
      <Table>
        <THead>
          <TR>
            <TH numeric>churned</TH>
          </TR>
        </THead>
        <TBody>
          <TR>
            <TD numeric>14</TD>
          </TR>
        </TBody>
      </Table>
    </div>
  );
}

const TRACE_ROWS = [
  { step: "01", agent: "data", ms: 1180, tokens: 412 },
  { step: "02", agent: "retriever", ms: 1080, tokens: 96 },
  { step: "03", agent: "code", ms: 1460, tokens: 288 },
  { step: "04", agent: "critic", ms: 1160, tokens: 340 },
] as const;

function DataDisplay() {
  return (
    <Section title="Data" note="Dense horizontally, breathing vertically. Numeric columns are right-aligned with tabular figures; wide tables scroll inside their own container so the page never does.">
      <Table>
        <THead>
          <TR>
            <TH>Step</TH>
            <TH>Agent</TH>
            <TH numeric>Duration</TH>
            <TH numeric>Tokens</TH>
          </TR>
        </THead>
        <TBody>
          {TRACE_ROWS.map((row) => (
            <TR key={row.step}>
              <TD>
                <span className="micro">{row.step}</span>
              </TD>
              <TD>
                <AgentBadge agent={row.agent} variant="dot" />
              </TD>
              <TD numeric>{(row.ms / 1000).toFixed(2)}s</TD>
              <TD numeric>{row.tokens}</TD>
            </TR>
          ))}
        </TBody>
      </Table>

      <div className="mt-6">
        <SqlPreview />
      </div>
    </Section>
  );
}

/* ── loading ─────────────────────────────────────────────────────────── */

function Loading() {
  return (
    <Section
      title="Loading"
      note="Skeletons are shaped like the content they replace and sized in the same units, so nothing shifts when the real content arrives."
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-4">
          <span className="micro">Answer</span>
          <div className="mt-3">
            <SkeletonParagraph lines={4} />
          </div>
        </div>
        <div className="rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-4">
          <span className="micro">Filament</span>
          <div className="mt-3 flex flex-col gap-4">
            <SkeletonLamp />
            <SkeletonLamp />
            <SkeletonLamp />
          </div>
        </div>
      </div>
      <div className="mt-4 flex gap-3">
        <Skeleton className="h-10 w-28" />
        <Skeleton className="h-10 flex-1" />
      </div>
    </Section>
  );
}

/* ── motion ──────────────────────────────────────────────────────────── */

function Motion() {
  const [lit, setLit] = React.useState(false);

  return (
    <Section
      title="Light and motion"
      note="One orchestrated moment only — the agent handoff. 120ms hover, 240ms state, 460ms handoff. Every movement is replaced by an immediate state change under prefers-reduced-motion."
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-5">
          <span className="micro">Lamplight</span>
          <div className="mt-5 flex items-center justify-center py-6">
            <span className="lamp-glow inline-flex items-center gap-2 rounded-[var(--r-pill)] border border-[var(--line)] bg-[var(--surface-2)] px-4 py-2">
              <Dot agent="supervisor" active />
              <span className="micro">SUPERVISOR · WORKING</span>
            </span>
          </div>
          <p className="text-[13px] text-[var(--text-muted)]">
            A soft radial bloom behind whatever is active. The only effect in the design — if it
            reads as a ring, it is wrong.
          </p>
        </div>

        <div className="rounded-[var(--r-panel)] border border-[var(--line)] bg-[var(--surface)] p-5">
          <span className="micro">Handoff · 460ms</span>
          <div className="mt-5 flex items-stretch gap-4 py-2">
            <div className="relative flex w-[2px] justify-center bg-[var(--line)]">
              {lit && (
                <span
                  key={String(lit)}
                  aria-hidden
                  className="travel absolute inset-0 w-[2px]"
                  style={{
                    background: "linear-gradient(to top, var(--data), var(--supervisor))",
                  }}
                />
              )}
            </div>
            <div className="flex flex-1 flex-col justify-between gap-4">
              <span className="flex items-center gap-2">
                <Dot agent="supervisor" active={lit} />
                <span className="micro">SUPERVISOR</span>
              </span>
              <span className="flex items-center gap-2">
                <Dot agent="data" active={lit} />
                <span className="micro">DATA</span>
              </span>
            </div>
          </div>
          <Button size="sm" className="mt-3" onClick={() => setLit((v) => !v)}>
            {lit ? "Reset" : "Run the handoff"}
          </Button>
        </div>
      </div>
    </Section>
  );
}
