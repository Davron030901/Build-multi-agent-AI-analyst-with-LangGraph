"""F13 - FastAPI backend, including the SSE contract the frontend depends on."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.api import app

client = TestClient(app)


def _sse_events(body: str) -> list[dict]:
    """Parse an SSE response body into JSON payloads."""
    events = []
    for line in body.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[len("data: "):]))
    return events


# --------------------------------------------------------------------------- #
# Meta                                                                         #
# --------------------------------------------------------------------------- #
def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "provider" in body and "web_search" in body and "tracing" in body


def test_config_lists_available_agents():
    body = client.get("/api/config").json()
    assert "retriever" in body["agents"]
    assert "data" in body["agents"]
    assert "code" in body["agents"]
    # web is only advertised when a Tavily key is configured
    assert ("web" in body["agents"]) == body["web_search_enabled"]


def test_rejects_an_empty_question():
    assert client.post("/api/ask", json={"question": ""}).status_code == 422


def test_rejects_an_oversized_question():
    assert client.post("/api/ask", json={"question": "x" * 5000}).status_code == 422


# --------------------------------------------------------------------------- #
# Ask                                                                          #
# --------------------------------------------------------------------------- #
@pytest.mark.live
@pytest.mark.e2e
def test_ask_returns_an_answer_with_sources(seeded_db):
    response = client.post(
        "/api/ask",
        json={"question": "How many customers churned in Q3 2025?",
              "session_id": "pytest-api", "use_memory": False},
    )
    assert response.status_code == 200
    body = response.json()
    assert "14" in body["answer"]
    assert body["steps"] and body["sources"]
    assert body["approved"] is True


@pytest.mark.live
@pytest.mark.e2e
def test_stream_emits_steps_then_an_answer(seeded_db):
    """The exact event contract the Next.js UI consumes."""
    with client.stream(
        "POST",
        "/api/ask/stream",
        json={"question": "How many active customers do we have?",
              "session_id": "pytest-api-stream", "use_memory": False},
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        events = _sse_events("".join(response.iter_text()))

    kinds = [e["type"] for e in events]
    assert "step" in kinds, "no step events - the live trace would be empty"
    assert kinds.count("answer") == 1, "expected exactly one answer event"
    assert kinds[-1] == "done", "stream must terminate with a done event"

    steps = [e for e in events if e["type"] == "step"]
    assert all({"node", "title", "label"} <= e.keys() for e in steps)
    assert any(e["node"] == "supervisor" for e in steps)
    assert any(e["node"] == "generate" for e in steps)

    answer = next(e for e in events if e["type"] == "answer")
    assert answer["answer"]
    assert "sources" in answer and "approved" in answer


def test_stream_reports_errors_as_events(monkeypatch):
    """A backend failure must arrive as an error event, not a dead connection."""
    import app.api as mod

    def boom(*_a, **_kw):
        raise RuntimeError("provider exploded")

    monkeypatch.setattr(mod, "ask_stream", boom)

    with client.stream(
        "POST", "/api/ask/stream", json={"question": "anything", "use_memory": False}
    ) as response:
        events = _sse_events("".join(response.iter_text()))

    assert any(e["type"] == "error" for e in events)
    assert events[-1]["type"] == "done"


def test_session_clear_is_idempotent():
    body = client.post("/api/session/clear", json={"session_id": "pytest-never-used"}).json()
    assert body["turns_deleted"] == 0
