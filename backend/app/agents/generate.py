"""Answer generation node.

Sits between the supervisor's `finish` decision and the critic. Drafts the
answer strictly from gathered evidence, and on a revision pass is told exactly
what the critic objected to - otherwise a revision loop would regenerate the
same rejected text and the graph would burn its whole budget.
"""

from __future__ import annotations

from typing import Optional

from app.config import Settings, get_settings
from app.llm import get_llm
from app.state import AgentState, evidence_blob

ANSWER_PROMPT = """Answer the user's question using ONLY the evidence below.

Question: {question}

Evidence:
{evidence}
{revision_block}
Rules:
- Ground every factual claim in the evidence. Do not add outside knowledge.
- Quote exact numbers from the [sql] and [code] evidence. Never estimate a
  number that a query already answered, and never round it silently.
- If the evidence does not answer part of the question, say plainly which part
  is unsupported. A partial, honest answer beats a complete, invented one.
- If a [sql] block says QUERY FAILED, do not invent the number it would have
  returned - state that the figure could not be retrieved.
- Be concise: a short paragraph, or a few bullets. No preamble.

Answer:"""

REVISION_BLOCK = """
Your previous answer was REJECTED by the critic:
  previous answer : {previous}
  rejection reason: {reason}

Write a NEW answer that fixes that specific problem. Do not repeat the rejected
claim unless the evidence above actually supports it.
"""


def generate(state: AgentState, settings: Optional[Settings] = None) -> dict:
    """Draft (or redraft) the answer from the collected evidence."""
    s = settings or get_settings()
    llm = get_llm(temperature=0, settings=s)

    revising = bool(state.get("revisions", 0)) and bool(state.get("answer"))
    prompt = ANSWER_PROMPT.format(
        question=state["question"],
        evidence=evidence_blob(state),
        revision_block=(
            REVISION_BLOCK.format(
                previous=state.get("answer", ""),
                reason=state.get("critic_reason", "(no reason recorded)"),
            )
            if revising
            else ""
        ),
    )

    try:
        raw = llm.invoke(prompt).content
        answer = (raw if isinstance(raw, str) else str(raw)).strip()
    except Exception as exc:  # noqa: BLE001 - must still produce terminal state
        return {
            "answer": f"The answer could not be generated ({type(exc).__name__}: {exc}).",
            "steps": state["steps"] + [f"generate(error: {type(exc).__name__})"],
        }

    label = "generate" if not revising else f"generate(revision {state['revisions']})"
    return {"answer": answer, "steps": state["steps"] + [label]}
