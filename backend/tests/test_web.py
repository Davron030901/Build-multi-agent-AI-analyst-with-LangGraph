"""F4 - web agent, tested in isolation.

The graded criterion has two halves: live results *and* a graceful skip with no
key. Both are covered here, the second offline.
"""

from __future__ import annotations

import dataclasses

import pytest

from app.agents.web import web_agent
from app.state import new_state


@pytest.mark.live
def test_returns_live_web_results(settings):
    if not settings.has_tavily:
        pytest.skip("no TAVILY_API_KEY configured")

    out = web_agent(new_state("What is retrieval augmented generation?"))

    assert out["documents"], "web agent returned nothing"
    assert out["sources"] and all(s["kind"] == "web" for s in out["sources"])
    assert any(s["ref"].startswith("http") for s in out["sources"]), "no URLs attached"
    assert any(step.startswith("web(") for step in out["steps"])


def test_skips_gracefully_without_a_key(settings):
    """No TAVILY_API_KEY: skip cleanly, do not crash, and make the skip visible."""
    keyless = dataclasses.replace(settings, tavily_api_key="")
    assert not keyless.has_tavily

    state = new_state("anything at all")
    out = web_agent(state, settings=keyless)

    assert out["steps"] == ["web(skipped: no TAVILY_API_KEY)"]
    # It must not invent evidence.
    assert "documents" not in out or out["documents"] == []


def test_search_failure_does_not_raise(settings, monkeypatch):
    """A rate limit or network error degrades the run, it does not end it."""
    import tavily

    class ExplodingClient:
        def __init__(self, *_a, **_kw):
            pass

        def search(self, *_a, **_kw):
            raise RuntimeError("429 rate limited")

    monkeypatch.setattr(tavily, "TavilyClient", ExplodingClient)

    forced = dataclasses.replace(settings, tavily_api_key="dummy-key")
    out = web_agent(new_state("anything"), settings=forced)
    assert "web(error: RuntimeError)" in out["steps"]


def test_preserves_existing_documents(settings, monkeypatch):
    import tavily

    class FakeClient:
        def __init__(self, *_a, **_kw):
            pass

        def search(self, *_a, **_kw):
            return {"results": [{"title": "T", "url": "https://example.com", "content": "body"}]}

    monkeypatch.setattr(tavily, "TavilyClient", FakeClient)
    forced = dataclasses.replace(settings, tavily_api_key="dummy-key")

    state = new_state("q")
    state["documents"] = ["earlier evidence"]
    out = web_agent(state, settings=forced)

    assert out["documents"][0] == "earlier evidence"
    assert "body" in out["documents"][1]
    assert out["sources"][0]["ref"] == "https://example.com"
