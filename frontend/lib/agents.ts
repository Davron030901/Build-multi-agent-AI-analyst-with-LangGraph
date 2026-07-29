/**
 * Agent identity in one place: hue, icon, label, and the one honest line about
 * what each does.
 *
 * Colour is data here, not decoration. `swatch` is the CSS variable, and the
 * `tint()` helper is the only sanctioned way to place an agent hue behind
 * content — 12% opacity, per the brief. There is deliberately no helper for a
 * filled agent-coloured block, because that is the thing that turns six warm
 * hues into noise.
 */

import { Boxes, Database, FileText, Globe, ShieldCheck, Terminal } from "lucide-react";
import type { LucideIcon } from "lucide-react";

import type { AgentName } from "./types";

export interface AgentMeta {
  name: AgentName;
  label: string;
  /** Uppercase, for Martian Mono micro-labels. */
  code: string;
  hue: string; // css var reference
  icon: LucideIcon;
  /** The pigment this hue is named after — used in the styleguide. */
  pigment: string;
  blurb: string;
}

export const AGENTS: Record<AgentName, AgentMeta> = {
  supervisor: {
    name: "supervisor",
    label: "Supervisor",
    code: "SUPERVISOR",
    hue: "var(--supervisor)",
    icon: Boxes,
    pigment: "Brass",
    blurb: "Reads the question, picks the next specialist, decides when it is done.",
  },
  retriever: {
    name: "retriever",
    label: "Retriever",
    code: "RETRIEVER",
    hue: "var(--retriever)",
    icon: FileText,
    pigment: "Clay",
    blurb: "Searches your uploaded documents and returns the passages it used.",
  },
  web: {
    name: "web",
    label: "Web",
    code: "WEB",
    hue: "var(--web)",
    icon: Globe,
    pigment: "Sage",
    blurb: "Searches the live web for anything outside your documents.",
  },
  data: {
    name: "data",
    label: "Data",
    code: "DATA",
    hue: "var(--data)",
    icon: Database,
    pigment: "Verdigris",
    blurb: "Writes and runs read-only SQL against your database.",
  },
  code: {
    name: "code",
    label: "Code",
    code: "CODE",
    hue: "var(--code)",
    icon: Terminal,
    pigment: "Mulberry",
    blurb: "Writes and runs Python for exact maths, tables and charts.",
  },
  critic: {
    name: "critic",
    label: "Critic",
    code: "CRITIC",
    hue: "var(--critic)",
    icon: ShieldCheck,
    pigment: "Iris",
    blurb: "Approves the answer, or sends it back for revision.",
  },
};

export const AGENT_ORDER: AgentName[] = [
  "supervisor",
  "retriever",
  "web",
  "data",
  "code",
  "critic",
];

/** The four the supervisor can delegate to. */
export const SPECIALISTS: AgentName[] = ["retriever", "web", "data", "code"];

/**
 * A 12%-opacity wash of an agent hue, for the background of an active row.
 * `color-mix` keeps it in the same colour space as the token, so it stays warm
 * in dark and cool-safe in light without a second set of values.
 */
export function tint(agent: AgentName, percent = 12): string {
  return `color-mix(in oklab, ${AGENTS[agent].hue} ${percent}%, transparent)`;
}

export function agentHue(agent: AgentName): string {
  return AGENTS[agent].hue;
}
