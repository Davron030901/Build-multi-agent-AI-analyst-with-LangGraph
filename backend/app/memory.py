"""F10 - Long-term memory.

A second Qdrant collection (`analyst_memory`) holding one point per completed
turn, embedded as `"Q: ...\\nA: ..."`. Before each new question the top-k most
similar past turns are retrieved and injected into the supervisor's prompt, so
follow-ups that depend on earlier context ("and the previous year?", "why is
that?") resolve correctly.

Turns are scoped by `session_id` and retrieved with a Qdrant payload filter, so
one user's history never leaks into another's conversation.

Failure here is always non-fatal: memory is an enhancement, and a broken memory
store must degrade to a stateless-but-working system rather than break answers.
"""

from __future__ import annotations

import uuid
from typing import Optional

from langchain_core.documents import Document
from qdrant_client.http import models as qmodels

from app.config import Settings, get_settings
from app.vectorstore import get_vectorstore

DEFAULT_SESSION = "default"
RECALL_K = 3

# How many of the most RECENT turns are always included, regardless of score.
#
# This is the crux of conversational memory. Pure similarity search is exactly
# backwards here: "And how many in Q4 of that same year?" is almost lexically
# disjoint from the turn it depends on, so it scores LOW - the more elliptical
# the follow-up, the more it needs history and the less similarity retrieves it.
# Measured: that question scored under 0.45 against the very turn that defined
# "that same year", memory came back empty, and the data agent guessed 2023.
#
# Recency covers the follow-up case; similarity covers callbacks to older turns.
RECENT_TURNS = 2

# Older turns must clear this cosine similarity to be worth the context.
MIN_SCORE = 0.45

# Ceiling on points scanned when ordering a session by recency. A chat session
# is small; this only bounds a pathological one.
MAX_SESSION_SCAN = 200


def _session_filter(session_id: str) -> qmodels.Filter:
    """Qdrant payload filter restricting recall to one conversation."""
    return qmodels.Filter(
        must=[
            qmodels.FieldCondition(
                key="metadata.session_id",
                match=qmodels.MatchValue(value=session_id),
            )
        ]
    )


def _session_points(session_id: str, settings: Settings) -> list:
    """Every stored point for one session, newest first.

    Ordering is done in Python on the `turn` payload field rather than with a
    Qdrant `order_by`, which would require declaring a payload index. Sessions
    are small enough that this is cheaper than the index.
    """
    from app.vectorstore import collection_exists, open_client

    client = open_client(settings)
    if not collection_exists(client, settings.collection_memory):
        return []

    points, _next = client.scroll(
        collection_name=settings.collection_memory,
        scroll_filter=_session_filter(session_id),
        limit=MAX_SESSION_SCAN,
        with_payload=True,
        with_vectors=False,
    )
    return sorted(
        points,
        key=lambda p: (p.payload or {}).get("metadata", {}).get("turn", 0),
        reverse=True,
    )


def _payload_text(point) -> str:
    """Extract the stored 'Q: ...\\nA: ...' text from a Qdrant point."""
    payload = point.payload or {}
    # langchain-qdrant stores the text under `page_content` and the dict passed
    # as `metadata` under `metadata`.
    text = payload.get("page_content")
    if text:
        return text
    meta = payload.get("metadata", {})
    return f"Q: {meta.get('question', '')}\nA: {meta.get('answer', '')}".strip()


def remember(
    question: str,
    answer: str,
    session_id: str = DEFAULT_SESSION,
    settings: Optional[Settings] = None,
) -> bool:
    """Store one completed turn. Returns False if memory was unavailable."""
    s = settings or get_settings()
    if not question.strip() or not answer.strip():
        return False

    try:
        # Monotonic per-session turn number, so recall can order by recency.
        turn = len(_session_points(session_id, s)) + 1

        store = get_vectorstore(collection=s.collection_memory, settings=s)
        store.add_documents(
            [
                Document(
                    page_content=f"Q: {question.strip()}\nA: {answer.strip()}",
                    metadata={
                        "session_id": session_id,
                        "turn": turn,
                        "question": question.strip(),
                        "answer": answer.strip(),
                    },
                )
            ],
            ids=[str(uuid.uuid4())],
        )
        return True
    except Exception:  # noqa: BLE001 - memory is best-effort
        return False


def recall(
    question: str,
    session_id: str = DEFAULT_SESSION,
    k: int = RECALL_K,
    settings: Optional[Settings] = None,
) -> list[str]:
    """Retrieve the past turns worth showing the graph, oldest first.

    Two sources, unioned:

    * **Recency** - the last `RECENT_TURNS` turns, unconditionally. This is what
      makes elliptical follow-ups work; see the comment on `RECENT_TURNS`.
    * **Similarity** - older turns scoring at least `MIN_SCORE`, for callbacks
      to something discussed much earlier in the conversation.

    Returns `[]` on any failure - memory is an enhancement, never a hard
    dependency.
    """
    s = settings or get_settings()

    recent_texts: list[str] = []
    try:
        recent_points = _session_points(session_id, s)[:RECENT_TURNS]
        recent_texts = [_payload_text(p) for p in recent_points]
        recent_texts = [t for t in recent_texts if t.strip()]
    except Exception:  # noqa: BLE001 - fall through to similarity only
        recent_texts = []

    similar_texts: list[str] = []
    if k > len(recent_texts):
        try:
            store = get_vectorstore(collection=s.collection_memory, settings=s, create=False)
            hits = store.similarity_search_with_score(
                question, k=k, filter=_session_filter(session_id)
            )
            similar_texts = [doc.page_content for doc, score in hits if score >= MIN_SCORE]
        except Exception:  # noqa: BLE001 - no memory yet, or store unavailable
            similar_texts = []

    # De-duplicate while preserving order: recent first, then older matches.
    seen: set[str] = set()
    merged: list[str] = []
    for text in [*recent_texts, *similar_texts]:
        if text not in seen:
            seen.add(text)
            merged.append(text)
        if len(merged) >= k:
            break

    # Oldest first reads as a transcript, which is how the condense prompt and
    # the supervisor prompt present it.
    return list(reversed(merged))


def clear_session(session_id: str, settings: Optional[Settings] = None) -> int:
    """Delete every stored turn for one session. Returns points deleted."""
    from app.vectorstore import collection_exists, open_client

    s = settings or get_settings()
    client = open_client(s)
    if not collection_exists(client, s.collection_memory):
        return 0

    before = client.count(collection_name=s.collection_memory, exact=True).count
    client.delete(
        collection_name=s.collection_memory,
        points_selector=qmodels.FilterSelector(filter=_session_filter(session_id)),
    )
    after = client.count(collection_name=s.collection_memory, exact=True).count
    return before - after
