"""F3 - Retriever agent (RAG over the ingested documents).

Signature is the standard node contract: `(state) -> partial state dict`.
Callable and testable with no graph, no supervisor and no other agent.
"""

from __future__ import annotations

from typing import Optional

from app.config import Settings, get_settings
from app.state import AgentState, Source, target_question
from app.vectorstore import similarity_search_with_score

TOP_K = 4


def retriever_agent(
    state: AgentState,
    k: int = TOP_K,
    settings: Optional[Settings] = None,
) -> dict:
    """Fetch the top-k document chunks most similar to the question.

    Appends to `documents` rather than replacing it, because the supervisor may
    route to both `retriever` and `web` for the same question and the second
    node must not discard the first one's evidence.
    """
    s = settings or get_settings()
    # Search the delegated sub-question. On "How many X, and why?" the whole
    # question embeds halfway between a count and a cause, retrieving neither
    # well; "Why did X happen?" alone retrieves the explanatory chunks.
    question = target_question(state)

    try:
        hits = similarity_search_with_score(question, k=k, settings=s)
    except Exception as exc:  # noqa: BLE001 - a dead vector store must not kill the graph
        return {
            "steps": state["steps"] + [f"retriever(error: {type(exc).__name__})"],
        }

    existing_docs = list(state.get("documents") or [])
    existing_sources = list(state.get("sources") or [])

    new_docs: list[str] = []
    new_sources: list[Source] = []
    for doc, score in hits:
        # Skip chunks already gathered on an earlier pass through this node.
        if doc.page_content in existing_docs:
            continue
        new_docs.append(doc.page_content)
        new_sources.append(
            Source(
                kind="document",
                title=f"{doc.metadata.get('title', 'document')} (score {score:.3f})",
                ref=str(doc.metadata.get("source", "")),
            )
        )

    return {
        "documents": existing_docs + new_docs,
        "sources": existing_sources + new_sources,
        "steps": state["steps"] + [f"retriever({len(new_docs)} chunks)"],
    }
