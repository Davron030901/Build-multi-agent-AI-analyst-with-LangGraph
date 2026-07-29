# Architecture

## The supervisor multi-agent graph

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

## Why each node exists

| Node | Feature | Job |
|---|---|---|
| `condense` | F10 | Rewrites "and Q4 of that same year?" into a standalone question using recalled turns. No-op (and no LLM call) on a first turn. |
| `supervisor` | F7 | Picks the next specialist **and the specific sub-question it should answer**. |
| `retriever` | F3 | Top-k similarity search over the Qdrant document collection. |
| `web` | F4 | Tavily search. Skips cleanly with no key. |
| `data` | F5 | Writes SQL, validates it is a single read-only `SELECT`, executes it. |
| `code` | F6 | Writes Python, runs it out-of-process with a hard timeout. |
| `generate` | — | Drafts the answer from gathered evidence only. |
| `critic` | F8 | Verifies against the evidence; approves or forces a revision. |

## Sub-task delegation

The supervisor emits `Route(next, subtask, reason)`. `subtask` is the single
sub-question the chosen specialist must answer.

This exists because of a measured failure. Given *"How many customers churned in
Q3 2025, and what was the main reason they left?"*, the data agent originally
saw the whole question and wrote a `GROUP BY churn_reason` query. The answer
then reported the largest bucket (6) as the total (14). Narrowing the delegation
to `"How many customers churned in Q3 2025?"` fixed it.

Narrowing introduced a second failure: a sub-task like *"What is the compound
monthly growth rate as a percentage?"* had silently dropped the operands
(`98,000 → 141,000 over 24 months`), so the code agent invented numbers. The
data and code agents therefore also receive the **original question as
reference-only context** — they answer the sub-task but take figures, units and
rounding from the full question. The retriever and web agents deliberately do
*not*: their input is an embedding/search query, where a narrow string retrieves
better.

## Evidence accumulation

`documents`, `sql_result` and `code_result` **append** across hops. A two-part
question such as *"How many active customers, and what is their total MRR?"*
issues two SQL hops; a bare assignment would let the second silently overwrite
the first, and the final answer would be missing half the question with nothing
in the trace to show why. Each appended block is prefixed with the sub-question
it answers, so the critic can match a number to the right part.

## Termination

Four independent mechanisms, so no single component failure can hang the graph:

| # | Mechanism | Where | Effect |
|---|---|---|---|
| 1 | `recursion_limit` (25) | compiled graph | Hard LangGraph step ceiling. `GraphRecursionError` is caught and converted into a partial answer. |
| 2 | `max_supervisor_steps` (6) | `supervisor` | Forces `finish` after N delegations, without calling the LLM. |
| 3 | `MAX_PER_AGENT` (2) | `supervisor` | Each specialist runs at most twice per question; an exhausted route is rewritten to `finish`. |
| 4 | `max_revisions` (2) | `critic` | Once spent, the answer ships with an explicit "did not pass verification" caveat. |

Mechanisms 2–4 are deterministic — they do not depend on the model cooperating.
A router outage, a critic that never approves, and a provider error each have a
dedicated test in `tests/test_graph.py`.

## Read-only SQL: two independent layers

1. **Static guard** (`app/sql_guard.py`) — strips markdown fences, removes
   comments and string literals so keywords cannot be hidden, rejects chained
   statements, and requires a single `SELECT`/`WITH`. 27 tests, including the
   classic `SELECT 1; DROP TABLE customers` bypass of a naive
   `startswith("select")` check.
2. **Read-only connection** (`app/db.py`) — the engine is opened through
   SQLite's `file:...?mode=ro` URI, so a write that somehow passes layer 1 still
   fails at the driver. `tests/test_data.py::test_connection_is_read_only`
   asserts this directly.

## Code sandbox

`app/sandbox.py` replaces `PythonREPLTool`, which `exec()`s model-written code
inside the API process where it can read `os.environ["OPENAI_API_KEY"]`.

| Layer | Mechanism | Platform |
|---|---|---|
| Process isolation | `subprocess` with `python -I -S` | all |
| Runtime cap | `communicate(timeout=…)`, then kill | all |
| No credentials | scrubbed child env (allowlist, no keys) | all |
| No repo access | throwaway temp cwd, deleted after | all |
| Stdlib only | `-S` hides site-packages | all |
| Memory/CPU ceiling | `RLIMIT_AS`, `RLIMIT_CPU`, `RLIMIT_FSIZE` | **POSIX only** |
| Static denylist | pre-flight regex scan | all |

**Honest limitation:** the hard memory ceiling is POSIX-only. On Windows you get
process isolation, the timeout, the scrubbed environment and the temp cwd — but
not an enforced memory cap. For untrusted multi-tenant use, run the API in a
container and set container-level limits.
