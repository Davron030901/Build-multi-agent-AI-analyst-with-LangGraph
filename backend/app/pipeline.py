"""One entry point that ties memory (F10), the graph (F9) and tracing (F12).

Everything that answers a question - the FastAPI endpoints, the evaluation
harness, the Gradio app, the CLI - goes through here, so no caller can
accidentally skip memory recall or run untraced.

    recall past turns  ->  run the graph  ->  store the turn  ->  return
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator, Optional

from app.config import Settings, get_settings
from app.memory import DEFAULT_SESSION, recall, remember
from app.graph import run as graph_run
from app.graph import stream as graph_stream
from app.state import AgentState, Source
from app.tracing import flush, get_callbacks


@dataclass
class Answer:
    """Result of one turn, shaped for both the API and the eval harness."""

    question: str  # what the user actually typed
    resolved_question: str  # after follow-up references were resolved (F10)
    answer: str
    steps: list[str]
    sources: list[Source]
    documents: list[str]
    sql_result: Optional[str]
    code_result: Optional[str]
    approved: bool
    revisions: int
    memory_used: list[str] = field(default_factory=list)

    @classmethod
    def from_state(
        cls,
        state: AgentState,
        memory_used: list[str],
        asked: Optional[str] = None,
    ) -> "Answer":
        """`asked` is the user's original wording; the graph may have rewritten
        `state["question"]` in the condense node."""
        resolved = state.get("question", "")
        return cls(
            question=asked if asked is not None else resolved,
            resolved_question=resolved,
            answer=state.get("answer", ""),
            steps=list(state.get("steps") or []),
            sources=list(state.get("sources") or []),
            documents=list(state.get("documents") or []),
            sql_result=state.get("sql_result"),
            code_result=state.get("code_result"),
            approved=bool(state.get("approved", False)),
            revisions=int(state.get("revisions", 0)),
            memory_used=memory_used,
        )

    def contexts(self) -> list[str]:
        """Every evidence string, for RAGAS `contexts` (F11)."""
        out = list(self.documents)
        if self.sql_result:
            out.append(self.sql_result)
        if self.code_result:
            out.append(self.code_result)
        return out

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "resolved_question": self.resolved_question,
            "answer": self.answer,
            "steps": self.steps,
            "sources": self.sources,
            "approved": self.approved,
            "revisions": self.revisions,
            "sql_result": self.sql_result,
            "code_result": self.code_result,
            "memory_used": self.memory_used,
        }


def ask(
    question: str,
    session_id: str = DEFAULT_SESSION,
    with_critic: bool = True,
    use_memory: bool = True,
    settings: Optional[Settings] = None,
) -> Answer:
    """Answer one question end to end, with memory and tracing."""
    s = settings or get_settings()

    past = recall(question, session_id=session_id, settings=s) if use_memory else []
    callbacks = get_callbacks(session_id=session_id, settings=s)

    state = graph_run(
        question,
        memory_context=past,
        with_critic=with_critic,
        settings=s,
        callbacks=callbacks,
    )
    result = Answer.from_state(state, past, asked=question)

    # Store the user's original wording - future recall is matched against how
    # people actually phrase things, not against a rewritten form.
    if use_memory and result.answer:
        remember(question, result.answer, session_id=session_id, settings=s)

    flush(s)
    return result


def ask_stream(
    question: str,
    session_id: str = DEFAULT_SESSION,
    with_critic: bool = True,
    use_memory: bool = True,
    settings: Optional[Settings] = None,
) -> Iterator[tuple[str, dict]]:
    """Stream `(node_name, node_output)` per completed node, then persist the turn.

    Yields a final `("done", {...})` event carrying the assembled answer, so the
    frontend does not have to reconstruct terminal state from the node deltas.
    """
    s = settings or get_settings()

    past = recall(question, session_id=session_id, settings=s) if use_memory else []
    callbacks = get_callbacks(session_id=session_id, settings=s)

    if past:
        yield "memory", {"memory_context": past, "steps": [f"memory({len(past)} past turn(s))"]}

    # Accumulate node deltas so the terminal event carries complete state.
    merged: dict = {
        "question": question,
        "answer": "",
        "steps": [],
        "sources": [],
        "documents": [],
        "sql_result": None,
        "code_result": None,
        "approved": False,
        "revisions": 0,
    }

    for node_name, node_output in graph_stream(
        question,
        memory_context=past,
        with_critic=with_critic,
        settings=s,
        callbacks=callbacks,
    ):
        if isinstance(node_output, dict):
            merged.update({k: v for k, v in node_output.items() if v is not None})
        yield node_name, node_output

    result = Answer.from_state(merged, past, asked=question)  # type: ignore[arg-type]

    if use_memory and result.answer:
        remember(question, result.answer, session_id=session_id, settings=s)

    flush(s)
    yield "done", result.to_dict()
