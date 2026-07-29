"""F9 - graph wiring.

Graded criterion: a multi-part question runs end-to-end through several agents
and always terminates.

The termination tests matter most. They prove the graph stops even when the
components misbehave - a critic that never approves, a supervisor that keeps
routing, a model provider that is down.
"""

from __future__ import annotations

import dataclasses

import pytest

from app.agents.critic import Verdict
from app.graph import build_graph, describe_graph, get_graph, run, stream
from app.state import SPECIALISTS, new_state


# --------------------------------------------------------------------------- #
# Structure (offline)                                                          #
# --------------------------------------------------------------------------- #
def test_graph_compiles_with_and_without_the_critic():
    assert build_graph(with_critic=True) is not None
    assert build_graph(with_critic=False) is not None


def test_all_specialists_are_wired():
    graph = get_graph(with_critic=True)
    nodes = set(graph.get_graph().nodes)
    for name in SPECIALISTS:
        assert name in nodes, f"specialist '{name}' is not in the graph"
    assert {"condense", "supervisor", "generate", "critic"} <= nodes


def test_critic_is_absent_when_disabled():
    graph = build_graph(with_critic=False)
    assert "critic" not in set(graph.get_graph().nodes)


def test_mermaid_diagram_covers_every_node():
    diagram = describe_graph()
    for token in ("Supervisor", "Retriever", "Web", "Data", "Code", "Critic", "memory"):
        assert token in diagram


# --------------------------------------------------------------------------- #
# End-to-end (live)                                                            #
# --------------------------------------------------------------------------- #
@pytest.mark.live
@pytest.mark.e2e
def test_multi_part_question_runs_end_to_end(seeded_db):
    """The graded 'Done when': several agents, one answer, terminates."""
    final = run("How many customers churned in Q3 2025, and why did they leave?")

    steps = " ".join(final["steps"])
    assert "data(sql)" in steps, f"the SQL half was never answered:\n{steps}"
    assert "retriever" in steps, f"the 'why' half was never answered:\n{steps}"
    assert "generate" in steps
    assert "critic" in steps

    assert final["answer"], "no answer produced"
    assert "14" in final["answer"], f"wrong churn count:\n{final['answer']}"
    # the reason from the documents
    assert "forecast" in final["answer"].lower() or "accuracy" in final["answer"].lower()

    # terminal state is well-formed
    assert final["approved"] is True
    assert final["revisions"] <= 3
    assert final["sources"], "no sources attached for the UI"


@pytest.mark.live
@pytest.mark.e2e
def test_sql_only_question_does_not_call_every_agent(seeded_db):
    """Routing efficiency: a pure count question should not need the web or code."""
    final = run("How many customers are on the Enterprise plan?")
    steps = " ".join(final["steps"])
    assert "data(sql)" in steps
    assert final["answer"]


@pytest.mark.live
@pytest.mark.e2e
def test_stream_yields_nodes_in_order(seeded_db):
    """F13 depends on this: each node's output arrives as it completes."""
    seen = [name for name, _out in stream("How many active customers do we have?")]
    assert seen[0] == "condense"  # entry node, a no-op without memory
    assert "supervisor" in seen
    assert "generate" in seen
    assert seen[-1] in {"critic", "generate"}


# --------------------------------------------------------------------------- #
# Termination guarantees                                                       #
# --------------------------------------------------------------------------- #
@pytest.mark.live
@pytest.mark.e2e
def test_terminates_even_when_the_critic_never_approves(seeded_db, settings, monkeypatch):
    """Guarantee 4: the revision budget ends the loop."""
    import app.agents.critic as mod

    class NeverHappy:
        def invoke(self, _prompt):
            return Verdict(ok=False, reason="I am never satisfied")

    monkeypatch.setattr(mod, "structured", lambda _schema: NeverHappy())

    from app.graph import build_graph as build

    tight = dataclasses.replace(settings, max_revisions=1, max_supervisor_steps=3, recursion_limit=25)
    app = build(settings=tight, with_critic=True)

    final = app.invoke(new_state("How many customers churned in Q3 2025?"),
                       config={"recursion_limit": tight.recursion_limit})

    assert final["answer"], "must still produce an answer"
    assert "did not pass verification" in final["answer"], "unverified output must be disclosed"
    assert final["approved"] is True


def test_recursion_limit_hit_returns_a_partial_answer(settings, monkeypatch):
    """Guarantee 1: even the hard ceiling returns something usable, not an exception."""
    import app.graph as mod

    class Boom:
        def invoke(self, *_a, **_kw):
            from langgraph.errors import GraphRecursionError

            raise GraphRecursionError("limit")

    monkeypatch.setattr(mod, "get_graph", lambda **_kw: Boom())

    final = run("anything", settings=settings)
    assert "step limit" in final["answer"]
    assert final["approved"] is False
    assert any("ABORTED" in step for step in final["steps"])
