"""F7 - supervisor routing.

Graded criterion: routes to `data` for a SQL question, `retriever` for a
document question, and eventually chooses `finish`.
"""

from __future__ import annotations

import dataclasses

import pytest

from app.agents.supervisor import (
    MAX_PER_AGENT,
    Route,
    _agent_run_counts,
    _delegation_count,
    supervisor,
)
from app.state import new_state

# --------------------------------------------------------------------------- #
# Live routing behaviour                                                       #
# --------------------------------------------------------------------------- #
ROUTING_CASES = [
    ("How many customers churned in Q3 2025?", "data"),
    ("How many active customers are on the Enterprise plan?", "data"),
    ("What is the average resolution time for P1 tickets?", "data"),
    ("Why did customers leave in Q3 2025?", "retriever"),
    ("What is our escalation policy for P1 tickets?", "retriever"),
    ("What caused the forecast accuracy regression?", "retriever"),
]


@pytest.mark.live
@pytest.mark.parametrize("question,expected", ROUTING_CASES)
def test_routes_to_the_right_specialist(question, expected):
    out = supervisor(new_state(question))
    assert out["plan"] == expected, f"{question!r} -> {out['plan']}, expected {expected}"
    assert out["steps"][-1].startswith(f"supervisor->{expected}")


@pytest.mark.live
def test_finishes_once_evidence_is_gathered():
    """The graded 'eventually chooses finish'."""
    state = new_state("How many customers churned in Q3 2025?")
    state["sql_result"] = (
        "SELECT COUNT(*) FROM customers WHERE churn_date BETWEEN '2025-07-01' AND '2025-09-30'\n-> 14"
    )
    state["steps"] = ["supervisor->data", "data(sql)"]

    out = supervisor(state)
    assert out["plan"] == "finish"


@pytest.mark.live
def test_multi_part_question_starts_with_a_specialist_not_finish():
    out = supervisor(new_state("How many customers churned in Q3 2025, and why?"))
    assert out["plan"] in {"data", "retriever"}


# --------------------------------------------------------------------------- #
# Deterministic guardrails (offline - no LLM involved)                         #
# --------------------------------------------------------------------------- #
def test_step_budget_forces_finish_without_calling_the_llm(settings):
    """Guard 1: past the delegation budget, the route is forced regardless of the model."""
    budget = dataclasses.replace(settings, max_supervisor_steps=2)
    state = new_state("anything")
    state["steps"] = ["retriever(4 chunks)", "data(sql)"]

    out = supervisor(state, settings=budget)
    assert out["plan"] == "finish"
    assert "step budget reached" in out["steps"][-1]


def test_exhausted_specialists_force_finish(settings):
    """Guard 2: every specialist at its per-question cap -> finish."""
    state = new_state("anything")
    state["steps"] = [
        step
        for name in ("retriever", "web", "data", "code")
        for step in [f"{name}(x)"] * MAX_PER_AGENT
    ]
    out = supervisor(state, settings=settings)
    assert out["plan"] == "finish"


def test_unavailable_route_is_rewritten_not_obeyed(settings, monkeypatch):
    """Guard 3: the LLM naming an exhausted agent must not cause a loop."""
    import app.agents.supervisor as mod

    class FakeStructured:
        def invoke(self, _prompt):
            return Route(next="retriever", reason="I want to retrieve again")

    monkeypatch.setattr(mod, "structured", lambda _schema: FakeStructured())

    state = new_state("anything")
    state["steps"] = ["retriever(4 chunks)"] * MAX_PER_AGENT  # retriever exhausted

    out = supervisor(state, settings=settings)
    assert out["plan"] == "finish"
    assert "rejected unavailable route 'retriever'" in out["steps"][-1]


def test_router_outage_still_terminates(settings, monkeypatch):
    import app.agents.supervisor as mod

    class Exploding:
        def invoke(self, _prompt):
            raise RuntimeError("provider down")

    monkeypatch.setattr(mod, "structured", lambda _schema: Exploding())
    out = supervisor(new_state("anything"), settings=settings)
    assert out["plan"] == "finish"
    assert "router error" in out["steps"][-1]


def test_web_is_not_offered_without_a_tavily_key(settings, monkeypatch):
    """A keyless web agent would waste a delegation on a guaranteed no-op."""
    import app.agents.supervisor as mod

    captured = {}

    class Capturing:
        def invoke(self, prompt):
            captured["prompt"] = prompt
            return Route(next="web", reason="search the web")

    monkeypatch.setattr(mod, "structured", lambda _schema: Capturing())
    keyless = dataclasses.replace(settings, tavily_api_key="")

    out = supervisor(new_state("anything"), settings=keyless)
    assert out["plan"] == "finish"  # 'web' was not an available option


def test_step_parsing():
    counts = _agent_run_counts(
        ["supervisor->data", "data(sql)", "supervisor->retriever", "retriever(4 chunks)", "code"]
    )
    assert counts == {"retriever": 1, "web": 0, "data": 1, "code": 1}
    assert _delegation_count(["data(sql)", "retriever(2 chunks)"]) == 2


def test_supervisor_arrow_steps_are_not_counted_as_agent_runs():
    """`supervisor->data` is a decision, not a delegation - it must not double-count."""
    assert _agent_run_counts(["supervisor->data"])["data"] == 0
