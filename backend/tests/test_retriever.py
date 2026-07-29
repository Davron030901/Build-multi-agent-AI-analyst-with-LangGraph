"""F3 - retriever agent, tested in isolation (no graph, no supervisor)."""

from __future__ import annotations

import pytest

from app.agents.retriever import retriever_agent
from app.state import new_state
from app.vectorstore import count


@pytest.mark.live
def test_returns_relevant_chunks_for_a_document_question(settings):
    if count(settings=settings) == 0:
        pytest.skip("vector store empty - run `python -m ingestion.ingest` first")

    out = retriever_agent(new_state("Why did customers churn in Q3 2025?"))

    assert out["documents"], "retriever returned no chunks"
    assert len(out["documents"]) <= 4

    # The correct chunks are the ones naming the actual causes.
    blob = " ".join(out["documents"]).lower()
    assert "forecast" in blob, "top chunks miss the dominant churn cause"
    assert any(term in blob for term in ("onboarding", "price")), "top chunks miss secondary causes"

    # Provenance is attached for the UI.
    assert out["sources"] and all(s["kind"] == "document" for s in out["sources"])
    assert any("q3" in s["ref"].lower() or "churn" in s["ref"].lower() for s in out["sources"])


@pytest.mark.live
def test_appends_to_existing_documents_rather_than_replacing(settings):
    if count(settings=settings) == 0:
        pytest.skip("vector store empty")

    state = new_state("What is the Growth plan price?")
    state["documents"] = ["a pre-existing piece of evidence"]

    out = retriever_agent(state)
    assert out["documents"][0] == "a pre-existing piece of evidence"
    assert len(out["documents"]) > 1


@pytest.mark.live
def test_records_a_step(settings):
    if count(settings=settings) == 0:
        pytest.skip("vector store empty")
    out = retriever_agent(new_state("support SLA for P1 tickets"))
    assert any(step.startswith("retriever") for step in out["steps"])


def test_missing_vector_store_does_not_raise(monkeypatch):
    """A dead vector store degrades the answer; it must not kill the graph."""
    import app.agents.retriever as mod

    def boom(*_args, **_kwargs):
        raise RuntimeError("qdrant is down")

    monkeypatch.setattr(mod, "similarity_search_with_score", boom)
    out = retriever_agent(new_state("anything"))
    assert "retriever(error: RuntimeError)" in out["steps"]
