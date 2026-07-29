"""F7 - Supervisor / Router.

An LLM with structured output picks the next specialist, or decides the answer
is ready. This is the brain that turns four independent agents into a team.

The LLM's choice is wrapped in **deterministic guardrails**, because a router
that can loop is a router that will loop:

* each specialist may run at most `MAX_PER_AGENT` times per question;
* after `max_supervisor_steps` delegations the route is forced to `finish`;
* a route to an agent that is exhausted or unavailable is rewritten, not obeyed.

Every override is written into `steps`, so a trace never lies about why a node
ran. Combined with the graph's `recursion_limit` (F9), termination does not
depend on the model behaving.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.llm import structured
from app.state import SPECIALISTS, AgentState

MAX_PER_AGENT = 2


class Route(BaseModel):
    """Structured routing decision."""

    next: str = Field(description="Exactly one of: retriever, web, data, code, finish")
    subtask: str = Field(
        default="",
        description=(
            "The ONE specific sub-question this agent must answer, as a complete "
            "standalone question. For 'How many X churned, and why?' routed to "
            "`data`, this is 'How many X churned?' - NOT the whole question."
        ),
    )
    reason: str = Field(default="", description="One short sentence explaining the choice.")


SUPERVISOR_PROMPT = """You are the supervisor of a team of specialist agents. \
Pick the ONE agent that should run next, or answer 'finish' when enough evidence \
has been gathered.

Your team:
- retriever : searches the company's internal documents (strategy reviews, churn
              postmortems, pricing, support policy). Use for "why", "what is our
              policy", "what happened" questions.
- web       : searches the live public internet. Use ONLY for facts that cannot
              be in internal documents or the database (current events, public
              companies, general knowledge).
- data      : writes and runs SQL against the company database (customers,
              orders, support_tickets, onboarding). Use for "how many",
              "how much", "average", "which customer", "what is the total".
- code      : writes and runs Python for exact arithmetic on numbers that are
              ALREADY gathered (percentages, growth rates, ratios, statistics).
              Do NOT use it to fetch data.
- finish    : enough evidence has been gathered; draft the answer.

Question: {question}

Steps taken so far: {steps}

Evidence gathered so far:
- documents : {n_docs} chunk(s) retrieved
- sql       : {sql_status}
- code      : {code_status}
{memory_block}{revision_block}
Rules:
- A question with several parts needs several agents. "How many X, and why?"
  needs `data` for the number AND `retriever` for the reason.
- Never pick an agent that has already produced good evidence for this question.
- Pick `code` only after the numbers it needs are already in evidence.
- Pick `finish` as soon as every part of the question is covered.

`subtask` must isolate ONE part of the question - the part this agent handles -
written as a complete standalone question. A specialist only sees its subtask,
so if you hand it the whole multi-part question it will answer the wrong half.
  Question: "How many customers churned in Q3 2025, and why did they leave?"
    -> next=data,      subtask="How many customers churned in Q3 2025?"
    -> next=retriever, subtask="Why did customers leave in Q3 2025?"

CARRY EVERY QUALIFIER into the subtask. A specialist cannot see the original
question, so anything you drop is lost: units, percentages, rounding, time
ranges, segments, sort order.
  "...growth rate as a percentage, to two decimal places"
    -> subtask MUST keep "as a percentage, to two decimal places".
Leave `subtask` empty when `next` is `finish`.

BEFORE choosing `finish`, re-read the original question clause by clause and
confirm each clause has matching evidence above. A two-part question needs TWO
pieces of evidence. If any clause is still uncovered, route to the agent that
covers it instead of finishing.

Which agent runs next?"""

REVISION_BLOCK = """
The critic REJECTED the previous answer for this reason:
  {reason}
Choose the agent that can close that specific gap, or 'finish' to redraft with
the evidence already gathered.
"""

MEMORY_BLOCK = """
Relevant earlier turns in this conversation:
{turns}
Use them to resolve references like "that", "those customers" or "the previous year".
"""


def _agent_run_counts(steps: list[str]) -> dict[str, int]:
    """How many times each specialist has already run, parsed from `steps`."""
    counts = dict.fromkeys(SPECIALISTS, 0)
    for step in steps:
        for name in SPECIALISTS:
            # steps look like "retriever(4 chunks)", "data(sql)", "code"
            if step == name or step.startswith(f"{name}("):
                counts[name] += 1
    return counts


def _delegation_count(steps: list[str]) -> int:
    return sum(_agent_run_counts(steps).values())


def _available(state: AgentState, settings: Settings) -> list[str]:
    """Specialists that may still be routed to."""
    counts = _agent_run_counts(state["steps"])
    options = [name for name in SPECIALISTS if counts[name] < MAX_PER_AGENT]
    # The web agent is pointless without a key; leave it out so the LLM cannot
    # burn a delegation on a guaranteed no-op.
    if not settings.has_tavily and "web" in options:
        options.remove("web")
    return options


def supervisor(state: AgentState, settings: Optional[Settings] = None) -> dict:
    """Decide the next node. Always returns a valid route in `plan`."""
    s = settings or get_settings()
    steps = list(state["steps"])
    options = _available(state, s)

    # --- deterministic guard 1: delegation budget exhausted ----------------
    if _delegation_count(steps) >= s.max_supervisor_steps:
        return {
            "plan": "finish",
            "steps": steps + ["supervisor->finish (step budget reached)"],
        }

    # --- deterministic guard 2: nothing left to delegate to ----------------
    if not options:
        return {
            "plan": "finish",
            "steps": steps + ["supervisor->finish (all specialists exhausted)"],
        }

    sql_result = state.get("sql_result")
    code_result = state.get("code_result")
    memory = state.get("memory_context") or []

    prompt = SUPERVISOR_PROMPT.format(
        question=state["question"],
        steps=steps or "(none yet)",
        n_docs=len(state.get("documents") or []),
        sql_status=sql_result if sql_result else "none",
        code_status=code_result if code_result else "none",
        memory_block=MEMORY_BLOCK.format(turns="\n".join(f"  - {t}" for t in memory)) if memory else "",
        revision_block=(
            REVISION_BLOCK.format(reason=state.get("critic_reason", ""))
            if state.get("revisions", 0) > 0 and state.get("critic_reason")
            else ""
        ),
    )

    try:
        decision: Route = structured(Route).invoke(prompt)
        choice = (decision.next or "").strip().lower()
        reason = (decision.reason or "").strip()
        subtask = (decision.subtask or "").strip()
    except Exception as exc:  # noqa: BLE001 - a router outage must still terminate
        return {
            "plan": "finish",
            "subtask": "",
            "steps": steps + [f"supervisor->finish (router error: {type(exc).__name__})"],
        }

    # --- deterministic guard 3: sanitise the model's choice ----------------
    if choice not in options and choice != "finish":
        original = choice or "(empty)"
        return {
            "plan": "finish",
            "subtask": "",
            "steps": steps + [f"supervisor->finish (rejected unavailable route '{original}')"],
        }

    # A missing or run-on subtask is worse than none: fall back to the full
    # question rather than sending the specialist a truncated fragment.
    if choice == "finish" or not subtask or len(subtask) > 3 * len(state["question"]) + 200:
        subtask = ""

    label = f"supervisor->{choice}"
    if subtask:
        label += f' ["{subtask}"]'
    elif reason:
        label += f" ({reason})"
    return {"plan": choice, "subtask": subtask, "steps": steps + [label]}
