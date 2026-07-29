"""F10 - long-term memory.

Graded criterion: a follow-up question uses the earlier turn's context.
"""

from __future__ import annotations

import uuid

import pytest

from app.memory import clear_session, recall, remember
from app.pipeline import ask


@pytest.fixture
def session():
    """An isolated session id, cleaned up afterwards."""
    sid = f"pytest-{uuid.uuid4().hex[:12]}"
    yield sid
    try:
        clear_session(sid)
    except Exception:  # noqa: BLE001 - cleanup must not fail the test
        pass


@pytest.mark.live
def test_stores_and_recalls_a_turn(session):
    assert remember(
        "How many customers churned in Q3 2025?",
        "14 customers churned in Q3 2025.",
        session_id=session,
    )

    hits = recall("how many churned in the third quarter?", session_id=session)
    assert hits, "the stored turn was not recalled"
    assert "14" in hits[0]


@pytest.mark.live
def test_sessions_are_isolated(session):
    other = f"{session}-other"
    remember("What is the Growth plan price?", "The Growth plan is $999/month.", session_id=session)

    try:
        assert recall("growth plan price", session_id=session), "own session should recall"
        assert not recall("growth plan price", session_id=other), "sessions must not leak"
    finally:
        clear_session(other)


@pytest.mark.live
@pytest.mark.e2e
def test_follow_up_question_resolves_using_earlier_context(seeded_db, session):
    """The graded 'Done when' - an elliptical follow-up is answered correctly.

    The first turn is deliberately a MULTI-PART question whose wording overlaps
    the follow-up only weakly. An earlier version of this test used the
    near-identical "How many customers churned in Q3 2025?", which similarity
    search retrieves easily - and it passed while the real elliptical case was
    broken, because recall was similarity-only and the follow-up scored below
    the threshold. Keep this phrasing.
    """
    first = ask(
        "How many customers churned in Q3 2025, and what was the main reason they left?",
        session_id=session,
    )
    assert "14" in first.answer, f"first turn wrong: {first.answer}"

    # "that same year" and the implied subject only resolve via memory.
    second = ask("And how many in Q4 of that same year?", session_id=session)

    assert second.memory_used, "the follow-up did not retrieve any past turn"
    assert any("Q3 2025" in turn or "14" in turn for turn in second.memory_used)
    assert "2025" in second.resolved_question, (
        f"condense did not resolve the year: {second.resolved_question!r}"
    )
    assert "7" in second.answer, f"follow-up wrong (expected 7): {second.answer}"


@pytest.mark.live
def test_recent_turns_are_recalled_regardless_of_similarity(session):
    """Recency, not similarity, is what makes elliptical follow-ups work."""
    remember(
        "What is our support escalation policy?",
        "Any P1 open longer than 4 hours escalates to the on-call engineering lead.",
        session_id=session,
    )
    # Semantically unrelated to the stored turn - similarity alone returns nothing.
    hits = recall("and what about that?", session_id=session)
    assert hits, "the immediately preceding turn must be recalled regardless of score"
    assert "escalat" in hits[-1].lower()


@pytest.mark.live
def test_recall_returns_oldest_first(session):
    remember("First question?", "First answer.", session_id=session)
    remember("Second question?", "Second answer.", session_id=session)

    hits = recall("anything", session_id=session)
    assert len(hits) >= 2
    assert "First" in hits[-2] and "Second" in hits[-1], (
        f"turns should read oldest-first as a transcript: {hits}"
    )


@pytest.mark.live
def test_empty_turns_are_not_stored(session):
    assert remember("", "an answer", session_id=session) is False
    assert remember("a question", "  ", session_id=session) is False


def test_recall_returns_empty_when_memory_is_unavailable(monkeypatch):
    """Memory is an enhancement - a broken store must not break answering."""
    import app.memory as mod

    def boom(*_a, **_kw):
        raise RuntimeError("qdrant down")

    monkeypatch.setattr(mod, "get_vectorstore", boom)
    assert recall("anything", session_id="x") == []
    assert remember("q", "a", session_id="x") is False
