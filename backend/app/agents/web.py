"""F4 - Web agent (Tavily search).

Graceful degradation is a graded requirement: with no `TAVILY_API_KEY` this node
must *skip cleanly*, not crash and not silently pretend it searched. It records
a `web(skipped: no TAVILY_API_KEY)` step so the skip is visible in the trace and
the critic can see the evidence gap.
"""

from __future__ import annotations

from typing import Optional

from app.config import Settings, get_settings
from app.state import AgentState, Source, target_question

MAX_RESULTS = 4


def web_agent(
    state: AgentState,
    max_results: int = MAX_RESULTS,
    settings: Optional[Settings] = None,
) -> dict:
    """Search the live web and append the results to `documents`."""
    s = settings or get_settings()
    question = target_question(state)  # the delegated sub-task, not the whole question

    # --- graceful skip: no key configured ---------------------------------
    if not s.has_tavily:
        return {"steps": state["steps"] + ["web(skipped: no TAVILY_API_KEY)"]}

    try:
        from tavily import TavilyClient

        response = TavilyClient(api_key=s.tavily_api_key).search(
            query=question,
            max_results=max_results,
            search_depth="basic",
        )
        hits = response.get("results", []) or []
    except Exception as exc:  # noqa: BLE001 - rate limit, network, bad key
        # A dead search provider degrades the answer; it must not end the run.
        return {"steps": state["steps"] + [f"web(error: {type(exc).__name__})"]}

    existing_docs = list(state.get("documents") or [])
    existing_sources = list(state.get("sources") or [])

    new_docs: list[str] = []
    new_sources: list[Source] = []
    for hit in hits:
        content = (hit.get("content") or "").strip()
        if not content:
            continue
        title = hit.get("title") or "web result"
        url = hit.get("url") or ""
        # Keep the URL inline so the critic can see the claim is web-sourced.
        new_docs.append(f"{title} ({url})\n{content}")
        new_sources.append(Source(kind="web", title=title, ref=url))

    return {
        "documents": existing_docs + new_docs,
        "sources": existing_sources + new_sources,
        "steps": state["steps"] + [f"web({len(new_docs)} results)"],
    }
