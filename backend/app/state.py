"""F1 - Shared state.

One `AgentState` object flows through every node of the LangGraph graph. Every
agent reads from it and returns a partial dict that LangGraph merges back in.

The eight fields required by the project spec are implemented verbatim. Four
extra fields are appended below them; each carries a one-line justification,
because "extend only if justified" is a hard constraint of the spec.

Reducer note: no `Annotated[..., add]` reducers are used. Every node returns the
*complete* new value for a key (e.g. `state["steps"] + ["retriever"]`), so
LangGraph's default last-write-wins merge is the correct semantics here. Adding
an `operator.add` reducer would double-append.
"""

from __future__ import annotations

from typing import List, Literal, Optional

# `typing_extensions.TypedDict`, not `typing.TypedDict`: pydantic (which
# LangGraph uses to build the state schema) cannot introspect the stdlib version
# on Python < 3.12, and raises PydanticUserError when the graph is compiled.
# The typing_extensions backport works identically on every supported version.
from typing_extensions import TypedDict

# The five destinations the supervisor may route to. Shared by F7 (Route model),
# F9 (conditional edge map) and the tests, so they can never drift apart.
AgentName = Literal["retriever", "web", "data", "code", "finish"]

SPECIALISTS: tuple[str, ...] = ("retriever", "web", "data", "code")
ROUTES: tuple[str, ...] = SPECIALISTS + ("finish",)


class Source(TypedDict):
    """Provenance for one piece of evidence, surfaced in the UI (F13)."""

    kind: str  # "document" | "web" | "sql" | "code" | "memory"
    title: str
    ref: str  # file path, URL, the SQL string, or "" when not applicable


class AgentState(TypedDict, total=False):
    # ---- required by the spec, exact shape --------------------------------
    question: str
    plan: str
    documents: List[str]
    sql_result: Optional[str]
    code_result: Optional[str]
    answer: str
    steps: List[str]
    revisions: int

    # ---- justified extensions --------------------------------------------
    # F7: the specific sub-question the supervisor delegated on this hop. Without
    # it a specialist sees only the whole multi-part question and answers the
    # wrong half - e.g. asked for a total, it returns a GROUP BY bucket instead.
    subtask: str
    # F8: the critic's rejection reason must reach the next generate() pass,
    # otherwise a revision loop repeats the identical answer forever.
    critic_reason: str
    # F8/F9: terminal verdict, read by the conditional edge after the critic.
    approved: bool
    # F10: past Q/A turns retrieved from long-term memory, fed to the supervisor.
    memory_context: List[str]
    # F13: the frontend must render "sources" per message; `documents` is a flat
    # list of strings and cannot say where a chunk came from.
    sources: List[Source]


def new_state(question: str, memory_context: Optional[List[str]] = None) -> AgentState:
    """Build a fully-populated initial state.

    Every key is initialised so that no node ever has to guard against a missing
    key with `state.get(...)` fallbacks.
    """
    return AgentState(
        question=question,
        plan="",
        documents=[],
        sql_result=None,
        code_result=None,
        answer="",
        steps=[],
        revisions=0,
        subtask="",
        critic_reason="",
        approved=False,
        memory_context=list(memory_context or []),
        sources=[],
    )


def target_question(state: AgentState) -> str:
    """What the *current* specialist should actually answer.

    The supervisor narrows a multi-part question to one sub-task per hop. When
    there is no sub-task (first hop, or a router that returned none), this falls
    back to the full question.

    Use this alone for *search queries* (retriever, web), where a narrow string
    embeds better. For agents that follow *instructions* (data, code), pair it
    with `original_question_note()` - a sub-task can silently drop the operands
    or the precision the instruction needs.
    """
    return (state.get("subtask") or "").strip() or state["question"]


def original_question_note(state: AgentState) -> str:
    """Background line giving a specialist the full question it was narrowed from.

    Empty when no narrowing happened, so single-part questions get no noise.

    Why this exists: a sub-task like "What is the compound monthly growth rate
    as a percentage?" is a faithful narrowing of the user's question but has
    lost `98,000 -> 141,000 over 24 months`. The specialist cannot recover those
    numbers and will invent them. It answers the sub-task; it reads the full
    question only for figures, units and precision.
    """
    subtask = (state.get("subtask") or "").strip()
    if not subtask or subtask == state["question"]:
        return ""
    return (
        f"\nFull user question, for reference only - take any figures, units, "
        f"date ranges or rounding requirements from it, but answer ONLY your "
        f"task above:\n  {state['question']}\n"
    )


def evidence_blob(state: AgentState) -> str:
    """Flatten all gathered evidence into one string.

    Used by the answer generator (F9) and the critic (F8) so both judge the
    answer against byte-identical evidence.
    """
    parts: List[str] = []

    docs = state.get("documents") or []
    for i, doc in enumerate(docs, start=1):
        parts.append(f"[doc {i}]\n{doc}")

    if state.get("sql_result"):
        parts.append(f"[sql]\n{state['sql_result']}")

    if state.get("code_result"):
        parts.append(f"[code]\n{state['code_result']}")

    mem = state.get("memory_context") or []
    for turn in mem:
        parts.append(f"[memory]\n{turn}")

    return "\n\n".join(parts) if parts else "(no evidence gathered)"
