/**
 * Every user-facing string.
 *
 * Centralised so an Uzbek locale can be added later without touching a single
 * component. Voice rules, applied throughout: sentence case, active voice,
 * plain verbs, no filler, no exclamation marks. A button's label names the
 * result it produces. Errors say what happened and the one thing to do next,
 * without apologising. Empty states invite an action rather than announcing
 * emptiness.
 */

export const copy = {
  app: {
    name: "Multi-Agent AI Analyst",
    tagline:
      "A supervisor routes your question to specialists, and a critic checks the answer before you see it.",
  },

  actions: {
    ask: "Ask",
    openConsole: "Open the console",
    stop: "Stop",
    retry: "Try again",
    copy: "Copy answer",
    copied: "Copied",
    export: "Export",
    rerun: "Ask again",
    showWork: "Show how this was answered",
    clearSession: "Start a new conversation",
    addDocuments: "Add documents",
    connectDatabase: "Connect a database",
    settings: "Settings",
    save: "Save keys",
    cancel: "Cancel",
    dismiss: "Dismiss",
  },

  theme: {
    toLight: "Switch to light",
    toDark: "Switch to dark",
  },

  status: {
    idle: "Ready",
    running: "Working",
    approved: "Verified",
    revising: "Revising",
    failed: "Failed",
    readOnly: "Read-only",
  },

  console: {
    placeholder: "Ask about your documents, your database, or the web…",
    hint: "Enter to send · Shift+Enter for a new line",
    emptyTitle: "Ask one question that needs more than one source.",
    emptyBody:
      "The supervisor will pick the specialists it needs and the critic will check the result before you see it.",
    examples: [
      {
        label: "Database and documents",
        text: "How many customers churned in Q3 2025, and why did they leave?",
      },
      {
        label: "Documents",
        text: "What is our first-response target for a P1 support ticket?",
      },
      {
        label: "Database and Python",
        text: "What percentage of customers churned in Q3 2025, and was that worse than 2024?",
      },
    ],
  },

  filament: {
    title: "Agent trace",
    stepBudget: (used: number, total: number) => `Step ${used} of ${total}`,
    handoff: (from: string, to: string) => `${from} → ${to}`,
    collapsed: "Show evidence",
    expanded: "Hide evidence",
    /** Announced via aria-live, so the trace is usable without sight. */
    announce: (agent: string) => `${agent} is working`,
    announceDone: (agent: string, ms: number) =>
      `${agent} finished in ${(ms / 1000).toFixed(1)} seconds`,
  },

  critic: {
    approved: "Verified",
    approvedBody: "The critic checked every figure against the evidence.",
    revising: (revision: number) =>
      `The critic sent this back — revision ${revision} is running.`,
    /** Reads as a feature, not a failure. */
    rejected: (reason: string) => `The critic sent this back: ${reason}`,
    unverified:
      "This answer did not pass verification. Read the figures against the evidence below before relying on it.",
  },

  evidence: {
    sources: "Sources",
    database: "Database",
    code: "Code",
    trace: "Trace",
    noSources: "This answer used no documents.",
    noDatabase: "The database was not queried for this answer.",
    noCode: "No code ran for this answer.",
    relevance: "Relevance",
    rows: (n: number) => `${n} ${n === 1 ? "row" : "rows"}`,
    page: (n: number) => `Page ${n}`,
    stdout: "Output",
    chart: "Chart",
  },

  summary: (parts: {
    agents: number;
    steps: number;
    revisions: number;
    seconds: number;
    tokens: number;
  }) =>
    [
      `${parts.agents} agents`,
      `${parts.steps} steps`,
      `${parts.revisions} ${parts.revisions === 1 ? "revision" : "revisions"}`,
      `${parts.seconds.toFixed(1)}s`,
      `${parts.tokens.toLocaleString()} tokens`,
    ].join(" · "),

  errors: {
    sqlBlocked: {
      title: "The query was blocked",
      body: "The Data agent may only read. It wrote a statement that changes data, so it was stopped before it reached the database.",
      action: "Rephrase the question as something to look up",
    },
    codeTimeout: {
      title: "The code ran out of time",
      body: "The Code agent's program passed its 15-second limit and was stopped.",
      action: "Ask for a smaller calculation",
    },
    webKeyMissing: {
      title: "Web search is off",
      body: "No Tavily key is set, so the Web agent is unavailable. Everything else still works.",
      action: "Add a key in settings",
    },
    retrievalEmpty: {
      title: "Nothing matched in your documents",
      body: "The Retriever found no passage related to this question.",
      action: "Add the document that covers it",
    },
    backendDown: {
      title: "Cannot reach the backend",
      body: "The API is not responding.",
      action: "Start it, or check the URL in settings",
    },
    stepBudget: {
      title: "The team reached its step limit",
      body: "This question needed more delegations than the budget allows, so it stopped rather than looping.",
      action: "Ask one part at a time",
    },
  },

  setup: {
    title: "API keys",
    body: "Keys stay in this browser and are sent only to your own backend.",
    required: "Required",
    optional: "Optional",
    keys: {
      gemini: { label: "Google Gemini", note: "Language model and embeddings. Free, no card." },
      qdrant: { label: "Qdrant", note: "Vector store. Leave blank to run it embedded." },
      tavily: { label: "Tavily", note: "Web search. Without it the Web agent is off." },
      langfuse: { label: "Langfuse", note: "Tracing. Without it runs are not recorded." },
    },
    degraded: (agent: string) => `${agent} is off until a key is added.`,
  },

  evaluation: {
    title: "Evaluation",
    subtitle: "How the system scores on a fixed test set, with and without the critic.",
    withCritic: "With critic",
    withoutCritic: "Without critic",
    delta: "Difference",
    metrics: {
      faithfulness: "Faithfulness",
      answerRelevancy: "Answer relevancy",
      contextPrecision: "Context precision",
      contextRecall: "Context recall",
      judge: "Judge score",
    },
    failureTable: "Where it went wrong",
    failureColumns: {
      question: "Question",
      agent: "Agent at fault",
      what: "What happened",
      fix: "Fix",
    },
  },

  a11y: {
    themeToggle: "Toggle colour theme",
    openSidebar: "Open conversations",
    closeSidebar: "Close conversations",
    openEvidence: "Open evidence",
    closeEvidence: "Close evidence",
    filamentRegion: "Agent trace",
    streaming: "Answer in progress",
  },
} as const;

export type Copy = typeof copy;
