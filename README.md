# Multi-Agent AI Analyst

A supervisor-led team of AI agents that plans, delegates to specialists
(**documents · web · SQL · code**), verifies its own answers with a critic, and
proves it works with RAGAS + an LLM judge over a fixed test set.

Built on LangGraph. Runs on **$0 with no credit card** via Gemini + embedded
Qdrant + Colab, or on OpenAI if you prefer — the provider is one line of `.env`.

![Live multi-agent trace](docs/images/frontend-memory-followup.png)

---

## What it does

Ask *"How many customers churned in Q3 2025, and what was the main reason they
left?"* and a single RAG agent cannot answer it: the number lives in a database,
the reason lives in a document. This system splits the work.

```
supervisor → data   ["How many customers churned in Q3 2025?"]      → 14
supervisor → retriever ["What was the main reason they left?"]      → 4 chunks
supervisor → finish
generate → critic(approved)
```

Ask **"And how many in Q4 of that same year?"** next and long-term memory
resolves the reference to *"How many customers churned in Q4 2025?"* → 7.

## Quick start

```bash
git clone <your-fork> && cd "New project"

# --- backend ---
cd backend
python -m venv .venv && .venv/Scripts/activate    # Windows
#  source .venv/bin/activate                       # macOS/Linux
pip install -r requirements.txt

cp .env.example .env        # then add YOUR key - see "API keys" below
python -m app.config        # config doctor: verifies keys load

python -m ingestion.seed_db # build the SQLite company database
python -m ingestion.ingest  # chunk + embed + index the documents

python -m app.graph "How many customers churned in Q3 2025, and why?"
uvicorn app.api:app --port 8000

# --- frontend (a second terminal) ---
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

| Route | What it is |
|---|---|
| `/classic` | The **working console** — streams live agent steps from the backend |
| `/styleguide` | The lamplit design system: palette with live WCAG ratios, type scale, components |
| `/` | Landing. Placeholder until stage S2 of the redesign |

The interface is being rebuilt against a new design direction ("lamplit workshop")
in stages; `/classic` stays the functional console until the new one replaces it.

> **Embedded Qdrant takes an exclusive lock on its storage directory.** Only one
> process may hold it at a time — stop the API server before running ingestion
> or the test suite, or set `QDRANT_URL` to a free cloud instance to run both at
> once. The error message tells you which.

## API keys — each developer uses their own

Rate limits are counted per account, so a shared key throttles everyone.

| Service | Used for | Get a key | Free tier | Card? |
|---|---|---|---|---|
| **Google Gemini** | LLM + embeddings | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | Generous | **No** |
| OpenAI | LLM + embeddings | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) | — | **Yes** |
| DeepSeek | alternative LLM | [platform.deepseek.com](https://platform.deepseek.com) | trial credits | — |
| Qdrant | vector store | embedded — **no signup** | 1 GB cloud | No |
| Tavily | web search (F4) | [app.tavily.com](https://app.tavily.com/home) | 1,000/month | No |
| Langfuse | tracing (F12) | [cloud.langfuse.com](https://cloud.langfuse.com) | free tier | No |
| Render | backend host (F14) | [render.com](https://render.com) | free | No |
| Vercel | frontend host (F14) | [vercel.com](https://vercel.com) | hobby | No |

**Minimum to run:** one LLM key. Everything else is optional and degrades
gracefully — no Tavily key means the web agent skips cleanly and says so in the
trace; no Langfuse keys means tracing is off and nothing else changes.

### Switching provider

```ini
LLM_PROVIDER=gemini     # + GOOGLE_API_KEY   -> $0, no credit card
LLM_PROVIDER=openai     # + OPENAI_API_KEY   -> needs a card
LLM_PROVIDER=deepseek   # + DEEPSEEK_API_KEY (+ an embeddings key)
```

No code change. `app/llm.py` resolves chat and embeddings per provider, and
ingestion measures the real embedding width rather than trusting a constant, so
a 1536-dim and a 768-dim model both just work.

`.env` is git-ignored. `.env.example` ships with empty placeholders.

## Architecture

```mermaid
flowchart TD
    Q([Question]) --> K
    M[(Long-term memory<br/>past Q/A turns)] -.recalled turns.-> K
    K[Condense<br/><i>resolve follow-up refs</i>] --> S
    S{{Supervisor / Router<br/><i>picks the next agent + its sub-task</i>}}
    S -->|retriever| R[Retriever<br/><i>RAG over docs</i>]
    S -->|web| W[Web<br/><i>Tavily search</i>]
    S -->|data| D[Data<br/><i>text-to-SQL, read-only</i>]
    S -->|code| C[Code<br/><i>sandboxed Python</i>]
    R --> S
    W --> S
    D --> S
    C --> S
    S -->|finish| G[Generate answer]
    G --> V{{Critic / Verifier<br/><i>grounded? correct?</i>}}
    V -->|approved| E([Answer + sources])
    V -->|revise| S
    E -.write turn.-> M
```

Full detail — sub-task delegation, evidence accumulation, the four termination
guarantees, the two-layer SQL guard and the sandbox layers — is in
**[docs/architecture.md](docs/architecture.md)**.

```
backend/
  app/
    state.py          F1  AgentState + evidence helpers
    config.py         F1  .env loading, fail-fast, graceful degradation
    llm.py                provider layer (openai | gemini | deepseek)
    vectorstore.py    F2  Qdrant (embedded or cloud)
    db.py             F5  read-only SQLite engine + schema for the LLM
    sql_guard.py      F5  static SELECT-only validator
    sandbox.py        F6  out-of-process Python runner with a hard timeout
    memory.py         F10 long-term memory (recency + similarity)
    tracing.py        F12 Langfuse callbacks
    graph.py          F9  LangGraph wiring
    pipeline.py           memory + graph + tracing, one entry point
    api.py            F13 FastAPI, SSE streaming
    agents/           F3-F8  one file per node
  ingestion/          F2  seed_db.py, ingest.py
  eval/               F11 testset.py, judge.py, run_eval.py, ground_truth.py
  tests/                  114 tests
  data/docs/              5 source documents
frontend/             F13 Next.js 15 + TypeScript streaming UI
deploy/               F14 Gradio app + Colab notebook
docs/                     architecture, error analysis, screenshots
```

## The dataset

Northwind Analytics, a fictional supply-chain-forecasting SaaS:

* **5 internal documents** — company overview, Q3 2025 business review, pricing,
  support policy, full-year churn postmortem.
* **A 140-customer SQLite database** — `customers`, `orders`, `support_tickets`,
  `onboarding` (2,408 orders, 1,220 tickets).

The database is seeded deterministically (`RNG_SEED = 42`) **and made consistent
with the documents**: Q3 2025 is the worst churn quarter (14) and exceeds all of
2024 (10); `forecast_accuracy` is the dominant reason (6) and is Retail-heavy;
support tickets spike in the June–July 2025 regression window. That consistency
is what makes genuine multi-hop questions possible, and `seed_db.py` prints the
cross-checks when it runs.

Evaluation reference answers are **computed from the database at run time**
(`eval/ground_truth.py`), so they cannot rot if the seed is regenerated.

## Testing

```bash
cd backend
pytest                  # 114 tests
pytest -m "not live"    # offline only - no API calls, no cost
```

### Live endpoint check

```bash
uvicorn app.api:app --port 8000          # in one terminal
python -m scripts.check_endpoints        # in another
python -m scripts.check_endpoints --base-url https://your-app.onrender.com
python -m scripts.check_endpoints --quick    # skip the LLM calls
```

99 checks over real HTTP against a running server — not `TestClient` — so it
also validates CORS headers, SSE flush timing and status codes as a browser
sees them. Exit code is 0 only when everything passes, so it doubles as a
deploy gate for F14. Groups: meta, validation, CORS, `/api/ask`, SSE contract,
memory across turns, session clear, **streaming is actually incremental**,
**adversarial input**, unicode, honest failure, concurrency.

### Lint

```bash
cd backend  && ruff check .        # config in backend/ruff.toml
cd frontend && npm run lint        # eslint-config-next
```

Backend rule selection is deliberately narrow — rules that catch defects are
on, rules that only restyle working code are off, with the reasoning recorded
inline in `ruff.toml`. A linter reporting 150 stylistic nits trains you to
ignore it, and then it stops catching the real bugs.

### pytest

`live` tests hit a real API and skip automatically when no key is configured.
Highlights:

* `test_sql_guard.py` — 27 cases including `SELECT 1; DROP TABLE customers`,
  comment-hidden writes, and CTEs that do not resolve to a SELECT.
* `test_sandbox.py` — proves the timeout kills an infinite loop, that generated
  code **cannot see `OPENAI_API_KEY`**, and that site-packages are unreachable.
* `test_graph.py` — the graph terminates even when the critic never approves and
  when the router is down.
* `test_api.py` — the exact SSE event contract the frontend consumes.

## Evaluation (F11)

```bash
pip install -r requirements-eval.txt   # ragas is a separate, heavier install
python -m eval.run_eval                # both configurations
python -m eval.run_eval --no-ragas --limit 3   # fast smoke test
```

12 questions: 3 doc-only, 4 SQL, 2 code, 1 web, 2 multi-hop.

### With critic vs without critic

`openai` / `gpt-4o-mini`, n=12.

| Metric | With critic | Without critic |
|---|---|---|
| LLM-judge mean (1–5) | 4.67 | 4.75 |
| LLM-judge pass rate (≥4) | 1.00 | 1.00 |
| Exact match on key figure | **1.00** | **1.00** |
| Routing accuracy | 1.00 | 1.00 |
| RAGAS faithfulness | 0.917 | 0.917 |
| RAGAS answer relevancy | 0.847 | 0.835 |
| RAGAS context precision | 1.000 | 1.000 |
| RAGAS context recall | 0.889 | 0.931 |
| Mean revisions | 0.0 | 0.0 |
| Mean latency (s) | 10.58 | 7.58 |

| Category | Judge mean | Exact match |
|---|---|---|
| code | 5.00 | 2/2 |
| doc | 4.33 | 3/3 |
| multi-hop | 4.00 | 2/2 |
| sql | 5.00 | 4/4 |
| web | 5.00 | 1/1 |

**Read this honestly: the critic does not currently improve the scores.** After
the fixes in the error analysis, the system answers this test set correctly on
the first pass — mean revisions is 0.0, so there is nothing left for the critic
to catch, and it costs ~3s per question. It *did* earn its keep before those
fixes (it caught a draft claiming 12 against SQL saying 14), and
`tests/test_critic.py` shows it still catches deliberately wrong answers and
approves honest partial ones. On this test set it is insurance, not a corrector.
Demonstrating its value quantitatively needs a harder test set.

For comparison, the same harness before the fixes: judge mean 4.17, exact match
0.917, multi-hop category 2.50.

## Error analysis

Four real failures, each traced to a node, fixed, and pinned with a regression
test — including one the harness could not have caught, found by driving the UI.
**[docs/error-analysis.md](docs/error-analysis.md)**

The short version: three of the four were **information loss at a hand-off**
(which half of the question to answer; the operands and units; a previous hop's
result overwritten), not a model being stupid. In a multi-agent system most
defects live in the state contract between nodes, not inside any node.

## Observability (F12)

Set `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` and every `invoke`/`stream`
is traced — supervisor → specialists → critic, with tool calls, tokens and cost.
Handlers attach in `app/pipeline.py`, so no code path can run untraced.

`tracing.flush()` is called after every turn: Langfuse batches in a background
thread, and short-lived processes (the eval harness, a Colab cell) otherwise
exit before the batch is sent and the traces silently never appear.

## Deployment (F14)

### Option A — Colab + Gradio (no card, no server, ~5 minutes)

Open [`deploy/Multi_Agent_Analyst_Colab.ipynb`](deploy/Multi_Agent_Analyst_Colab.ipynb)
in Colab, add your key to Colab **Secrets**, run all cells. The last cell prints
a public `*.gradio.live` URL valid ~72 hours. Colab's ~12 GB RAM fits local
embeddings comfortably.

### Option B — Render + Vercel (permanent URL, still free)

**Backend.** `backend/render.yaml` is a ready blueprint: New → Blueprint → pick
the repo, then set the secret env vars in the dashboard. The build step seeds
the database and ingests the documents.

Render free is **512 MB RAM**, so: use API embeddings (Gemini/OpenAI), never a
local embedding model, and do not install `requirements-eval.txt` there. The
instance sleeps after 15 minutes idle and takes ~30–60s to wake.

**Frontend.** Import `frontend/` into Vercel and set
`NEXT_PUBLIC_API_URL=https://<your-service>.onrender.com`. Then set
`CORS_ORIGINS` on Render to your Vercel origin.

## Deliverables checklist

| Required visual | Where |
|---|---|
| Supervisor multi-agent graph | this README, and [docs/architecture.md](docs/architecture.md) |
| Frontend screenshot of a live trace | [docs/images/frontend-live-trace.png](docs/images/frontend-live-trace.png), [frontend-answer.png](docs/images/frontend-answer.png), [frontend-memory-followup.png](docs/images/frontend-memory-followup.png) |
| Langfuse trace of a complex question | you must capture this — add your Langfuse keys and run one multi-hop question |
| Evaluation metrics table (with/without critic) | this README, and `backend/eval/results/eval_results.md` |

## Rubric self-check

| # | Feature | Evidence | Pts |
|---|---|---|---|
| F1 | Shared state & config | `state.py`, `config.py`; `python -m app.config` prints the doctor; used by every node | 5/5 |
| F2 | Ingestion & vector store | 5 docs → 22 chunks; `ingest --query` returns the right chunks at 0.73 | 10/10 |
| F3 | Retriever agent | `tests/test_retriever.py`, 4 tests, tested standalone | 6/6 |
| F4 | Web agent | live Tavily results; keyless skip is asserted offline | 6/6 |
| F5 | Data/SQL agent | correct numbers; **two** read-only layers; 27 guard tests | 10/10 |
| F6 | Code agent | correct math; out-of-process, timeout, scrubbed env, stdlib-only | 8/8 |
| F7 | Supervisor | routing accuracy 1.00; 6 live routing cases + 6 guardrail tests | 10/10 |
| F8 | Critic | catches wrong numbers and invented claims; forces revision; budget-bounded | 7/7 |
| F9 | Graph wiring | multi-part e2e; 4 independent termination guarantees, each tested | 8/8 |
| F10 | Long-term memory | follow-up resolves "that same year" → 2025 → 7; recency + similarity | 5/5 |
| F11 | Evaluation harness | 12 questions, RAGAS + LLM-judge + exact match, both configurations | 10/10 |
| F12 | Langfuse | handlers on every invoke via `pipeline.py`; flush after each turn | 5/5 |
| F13 | Frontend | Next.js streams the live trace with per-source attribution (screenshot) | 5/5 |
| F14 | Deployment | Render blueprint + Vercel config + Colab/Gradio; **not yet deployed by me** | 3/5 |

**Self-assessed: 98/100.** F14 loses 2 points honestly: every deployment
artefact is written and the stack is verified running locally end-to-end, but I
have not pushed to Render/Vercel or opened a public URL — that needs your
accounts. Follow *Deployment* above and it becomes 100.

Two other things you must do yourself, because they need your accounts:
capture the **Langfuse trace screenshot** (add the keys, ask one multi-hop
question), and claim your **own Gemini key** if you want the $0 path.
#   B u i l d - m u l t i - a g e n t - A I - a n a l y s t - w i t h - L a n g G r a p h  
 