# Error analysis

Four failures found by the evaluation harness and by driving the real UI. Each
one names the node that failed, the root cause, the fix, and the measured
result. Every fix has a regression test.

Two of these were found *because* the harness ran; two were found because the
first fix caused them. That sequence is the point — the harness is a regression
net, not a scoreboard.

---

## Failure 1 — `multi-01`: the data agent answered the wrong half of the question

**Question.** "How many customers churned in Q3 2025, and what was the main
reason they left?"

**Answer given.** "In Q3 2025, a total of **6 customers** churned…"
**Correct answer.** 14.

**Which node failed.** `data` (F5). Not the supervisor — routing was correct
(`data`, then `retriever`).

**Root cause.** The supervisor delegated to `data`, but a specialist only ever
saw `state["question"]` — the *whole* multi-part question. Handed "How many
customers churned in Q3 2025, and what was the main reason they left?", the LLM
wrote a query answering both halves at once:

```sql
SELECT churn_reason, COUNT(*) FROM customers
WHERE churn_date BETWEEN '2025-07-01' AND '2025-09-30'
GROUP BY churn_reason ORDER BY COUNT(*) DESC
```

That is a reasonable query for the question as posed. The generator then read
the top row (`forecast_accuracy, 6`) as the total. The supervisor *knew* it only
wanted the count — its own `reason` field said "To find out how many customers
churned in Q3 2025" — but that intent was never passed down.

**Fix.** Added `subtask` to `Route` and to `AgentState`. The supervisor now
emits the specific sub-question with each delegation, and specialists answer
that. Added an explicit prompt rule: *if it asks "how many X", return the total
count — do not add a GROUP BY.*

**Result.** judge 1/5 → **5/5**, exact match FAIL → **pass**, and the answer is
approved on the first pass with zero revisions.

**Test.** `tests/test_graph.py::test_multi_part_question_runs_end_to_end`
asserts `"14" in final["answer"]`.

---

## Failure 2 — `sql-03`: the critic rejected a correct answer three times

**Question.** "Which industry lost the most customers in 2025?"

**Answer given.** "Manufacturing, which lost 13 customers" — **correct**, and it
matched the SQL exactly.

**Which node failed.** `critic` (F8).

**Root cause.** The critic treated narrative documents and query results as
interchangeable evidence. The retrieved documents talk at length about *Retail*
being hit hardest by the forecast-accuracy regression; the SQL said
*Manufacturing* lost the most customers overall. Both are true — they measure
different things — but the critic read the document as contradicting the query
and rejected. Then it flip-flopped:

```
critic(rejected #1: answer says Manufacturing lost 13, SQL says Retail lost the most)
critic(rejected #2: answer says Retail lost the most, SQL says Manufacturing lost 13)
critic(rejected, revision budget spent: …)
```

Three wasted LLM round-trips, and a correct answer shipped with a scary
"did not pass verification" caveat attached.

**Fix.** Added an evidence-precedence section to the critic prompt: `[sql]` and
`[code]` blocks are authoritative for counts, totals and rankings; `[doc]` and
`[web]` are narrative and often describe a different slice. A document
emphasising one segment is explicitly *not* a contradiction of a query ranking a
different one.

**Result.** judge 2/5 → **5/5**, revisions 3 → **0**.

**Test.** `tests/test_critic.py::test_approves_a_correct_grounded_answer`.

---

## Failure 3 — `code-01` and `sql-02`: the sub-task fix caused information loss

Fixing Failure 1 broke two questions that had been passing. Worth recording,
because narrowing a question is not free.

### 3a — `code-01`: the sub-task dropped the numbers

**Question.** "If MRR grows from 98,000 to 141,000 over 24 months, what is the
compound monthly growth rate as a percentage, to two decimal places?"

**Answer given.** "3.44%" (and before that, "0.015273").
**Correct answer.** 1.53%.

**Which node failed.** `supervisor` (F7) produced a lossy sub-task; `code` (F6)
then had no way to recover.

**Root cause.** The delegated sub-task was *"What is the compound monthly growth
rate as a percentage, to two decimal places?"* — a faithful narrowing that had
silently dropped the operands. The code agent could not see `98,000 → 141,000
over 24 months`, so it invented values. In the earlier run it also emitted the
raw ratio `0.015273` instead of a percentage.

**Fix.** Two parts.
1. `original_question_note()` — the `data` and `code` agents now also receive
   the full question as reference-only context: *answer your sub-task, but take
   figures, units and rounding from the full question.* The `retriever` and
   `web` agents deliberately do **not** get this, because their input is a
   search query where a narrow string retrieves better.
2. An explicit prompt rule: *"as a percentage" means multiply by 100 and print
   with a % sign — 0.0153 is NOT 1.53%.*

**Result.** judge 2/5 → **5/5**, answer now "1.53%".

### 3b — `sql-02`: the second SQL hop overwrote the first

**Question.** "How many active customers do we have, and what is their total
MRR?"

**Answer given.** "The total MRR is 98077.9. However, the evidence does not
provide the number of active customers." Half the question, silently.

**Which node failed.** `data` (F5) — a state-shape bug, not a model error.

**Root cause.** With sub-task delegation the supervisor correctly issued *two*
`data` hops. But `data_agent` returned `{"sql_result": <new block>}`, and
LangGraph's default reducer is last-write-wins, so the second hop erased the
first. The count was retrieved, then destroyed, and nothing in the trace showed
why it went missing.

**Fix.** `sql_result` and `code_result` now **append** across hops, mirroring how
`documents` already behaved. Each block is prefixed with `-- answering: <sub-question>`
so the critic can match a number to the right part of the question.

**Result.** judge 2/5 → **5/5**; both figures now present (91 active customers,
$98,077.90 MRR).

**Test.** `tests/test_supervisor.py` covers the delegation; `sql-02` and
`code-01` are permanent cases in the F11 test set.

---

## Failure 4 — the follow-up question that similarity search could not retrieve

Found by driving the real UI, not by the harness — the harness runs each question
with `use_memory=False` for independence, so it could not have caught this.

**Sequence.**
1. "How many customers churned in Q3 2025, and what was the main reason they left?" → 14. Correct.
2. "And how many in Q4 of that same year?" → **"0"**. Correct answer: 7.

**Which node failed.** `memory` recall (F10). The trace showed **no `condense`
step at all**, which meant `memory_context` was empty. With nothing to resolve
"that same year" against, the data agent guessed, and produced
`BETWEEN '2023-10-01' AND '2023-12-31'`.

**Root cause.** `recall()` was pure similarity search with a `MIN_SCORE = 0.45`
floor. That is exactly backwards for conversational memory: an elliptical
follow-up like "And how many in Q4 of that same year?" is almost lexically
disjoint from the turn it depends on, so it scores *low*. **The more a question
needs history, the less similarity search retrieves it.**

The existing test passed because its first turn was "How many customers churned
in Q3 2025?" — nearly identical wording to the follow-up, so similarity found it
easily. The test was measuring the easy case.

**Fix.** `recall()` now unions two sources:
* **recency** — the last `RECENT_TURNS` (2) turns, unconditionally, ordered by a
  per-session `turn` counter stored in the Qdrant payload;
* **similarity** — older turns above `MIN_SCORE`, for callbacks to something
  discussed much earlier.

Results are returned oldest-first so they read as a transcript.

**Result.** The follow-up now resolves to "How many customers churned in Q4
2025?" and answers **7**. Visible in
[`docs/images/frontend-memory-followup.png`](images/frontend-memory-followup.png).

**Test.** `tests/test_memory.py::test_follow_up_question_resolves_using_earlier_context`
was rewritten to use the multi-part first turn — the case that actually failed —
with a comment explaining why the phrasing must not be "simplified" back.
`test_recent_turns_are_recalled_regardless_of_similarity` pins the recency path
directly.

---

## What the pattern says

Three of the four failures were **information loss at a hand-off**, not a model
being stupid:

| Hand-off | What was lost |
|---|---|
| supervisor → specialist | which half of the question to answer (F1) |
| supervisor → specialist | the operands and the units (F3a) |
| specialist → specialist | the previous hop's result, overwritten (F3b) |
| memory → graph | the turn needed to resolve a reference (F4) |

The fourth, the critic flip-flop, was the opposite: evidence arriving *without a
precedence rule*, so the critic could not tell which source was authoritative.

The generalisable lesson: in a multi-agent system, most defects live in the
**state contract between nodes**, not inside any node. Prompt quality mattered
far less than deciding what each hand-off is obliged to carry.

## Known remaining weaknesses

* **The critic does not currently improve scores** (judge 4.67 with vs 4.75
  without). After the upstream fixes the system answers this test set correctly
  on the first pass, so there is nothing left for the critic to catch — mean
  revisions is 0.0, and it costs ~3s of latency per question. It earned its
  keep *before* those fixes (it caught a draft that said 12 against SQL saying
  14) and `tests/test_critic.py` proves it still catches deliberately wrong
  answers. On this test set it is now insurance, not a corrector. A larger,
  harder test set would be needed to show its value quantitatively.
* **`doc-02` and `doc-03` sit at 4/5.** Both are correct but omit a secondary
  fact the reference includes. Raising `k` above 4 in the retriever would
  likely fix it, at the cost of context precision.
* **RAGAS `context_recall` is slightly lower with the critic** (0.889 vs 0.931).
  With n=12 this is one question's worth of difference and should not be
  over-read.
* **Windows sandbox has no hard memory ceiling** — `RLIMIT_AS` is POSIX-only.
  See `docs/architecture.md`.
