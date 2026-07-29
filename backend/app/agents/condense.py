"""F10 - Question condensation (the entry node).

Long-term memory only half-works if the recalled turns reach the *supervisor*.
The specialists need them too: given "And how many in Q4 of that same year?",
the data agent must write SQL for 2025, and the retriever must search for the
right topic. Passing memory into every specialist prompt separately would be
four places to keep in sync, so instead the question is resolved into a
standalone one **once**, at the entry to the graph.

    memory: "Q: How many customers churned in Q3 2025? A: 14 ..."
    asked : "And how many in Q4 of that same year?"
    -> resolved: "How many customers churned in Q4 2025?"

Costs nothing when there is no memory: the node returns immediately without an
LLM call, so first turns are unaffected.
"""

from __future__ import annotations

from typing import Optional

from app.config import Settings, get_settings
from app.llm import get_llm
from app.state import AgentState

CONDENSE_PROMPT = """Rewrite the follow-up question as a standalone question.

Earlier turns in this conversation:
{history}

Follow-up question: {question}

Rules:
- Resolve every reference: "that year", "those customers", "it", "the previous
  one", "and Q4?" - replace them with the explicit subject from the history.
- Keep the user's intent and scope exactly. Do not answer it, do not add
  constraints they did not ask for, and do not broaden it.
- If the question is already standalone, return it completely unchanged.
- Output ONLY the rewritten question. No preamble, no quotes, no explanation."""


def condense(state: AgentState, settings: Optional[Settings] = None) -> dict:
    """Resolve an elliptical follow-up into a standalone question."""
    memory = state.get("memory_context") or []
    question = state["question"]

    # No history -> nothing to resolve. No LLM call.
    if not memory:
        return {}

    s = settings or get_settings()

    try:
        raw = get_llm(temperature=0, settings=s).invoke(
            CONDENSE_PROMPT.format(
                history="\n\n".join(memory),
                question=question,
            )
        ).content
        resolved = (raw if isinstance(raw, str) else str(raw)).strip().strip('"')
    except Exception as exc:  # noqa: BLE001 - fall back to the raw question
        return {"steps": state["steps"] + [f"condense(error: {type(exc).__name__}, using original)"]}

    # A rewrite that lost the question, or ballooned, is worse than the original.
    if not resolved or len(resolved) > 4 * len(question) + 200:
        return {"steps": state["steps"] + ["condense(rejected rewrite, using original)"]}

    if resolved.strip().lower() == question.strip().lower():
        return {"steps": state["steps"] + ["condense(already standalone)"]}

    return {
        "question": resolved,
        "steps": state["steps"] + [f"condense -> {resolved}"],
    }
