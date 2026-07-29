"""F9 - LangGraph wiring.

    question + recalled memory
       |
       v
  [condense]  resolves "and Q4 of that year?" -> a standalone question
       |
       v
  [supervisor] <---------------------------+
       |  conditional on state["plan"]      |
       +--> retriever --+                   |
       +--> web --------+                   | revise
       +--> data -------+--> back to        |
       +--> code -------+    supervisor     |
       |                                    |
       +--> "finish" --> [generate] --> [critic]
                                          |
                                          +--> approved --> END

Termination is guaranteed by four independent mechanisms, so no single failure
(a looping router, a critic that never approves, a model outage) can hang it:

1. `recursion_limit` on the compiled graph - a hard LangGraph step ceiling.
2. `max_supervisor_steps` - the supervisor forces `finish` after N delegations.
3. `MAX_PER_AGENT` - each specialist may run at most twice per question.
4. `max_revisions` - the critic ships the answer with a caveat once spent.

`GraphRecursionError` is also caught in `run()` and converted into a partial
answer, so even hitting the ceiling returns something usable to the caller.
"""

from __future__ import annotations

from typing import Any, Iterator, Optional

from langgraph.errors import GraphRecursionError
from langgraph.graph import END, StateGraph

from app.agents.code import code_agent
from app.agents.condense import condense
from app.agents.critic import critic, route_after_critic
from app.agents.data import data_agent
from app.agents.generate import generate
from app.agents.retriever import retriever_agent
from app.agents.supervisor import supervisor
from app.agents.web import web_agent
from app.config import Settings, get_settings
from app.state import SPECIALISTS, AgentState, new_state

# Node names, kept in one place so the edge map cannot drift from the node set.
CONDENSE = "condense"
SUPERVISOR = "supervisor"
GENERATE = "generate"
CRITIC = "critic"


def build_graph(settings: Optional[Settings] = None, with_critic: bool = True):
    """Compile the multi-agent graph.

    `with_critic=False` bypasses the verifier entirely (generate -> END). The
    evaluation harness (F11) uses it to measure the critic's contribution.
    """
    s = settings or get_settings()

    graph = StateGraph(AgentState)

    # --- nodes ------------------------------------------------------------
    # `condense` is the entry point: it resolves an elliptical follow-up against
    # long-term memory BEFORE any specialist sees the question, so the data
    # agent writes SQL for the right year. It is a no-op on a first turn.
    graph.add_node(CONDENSE, lambda state: condense(state, settings=s))
    graph.add_node(SUPERVISOR, lambda state: supervisor(state, settings=s))
    graph.add_node("retriever", lambda state: retriever_agent(state, settings=s))
    graph.add_node("web", lambda state: web_agent(state, settings=s))
    graph.add_node("data", lambda state: data_agent(state, settings=s))
    graph.add_node("code", lambda state: code_agent(state, settings=s))
    graph.add_node(GENERATE, lambda state: generate(state, settings=s))
    if with_critic:
        graph.add_node(CRITIC, lambda state: critic(state, settings=s))

    graph.set_entry_point(CONDENSE)
    graph.add_edge(CONDENSE, SUPERVISOR)

    # --- supervisor -> specialist | generate -------------------------------
    graph.add_conditional_edges(
        SUPERVISOR,
        lambda state: state["plan"],
        {
            "retriever": "retriever",
            "web": "web",
            "data": "data",
            "code": "code",
            "finish": GENERATE,
        },
    )

    # --- every specialist reports back to the supervisor -------------------
    for name in SPECIALISTS:
        graph.add_edge(name, SUPERVISOR)

    # --- generate -> critic -> END | supervisor ----------------------------
    if with_critic:
        graph.add_edge(GENERATE, CRITIC)
        graph.add_conditional_edges(
            CRITIC,
            route_after_critic,
            {"finish": END, "revise": SUPERVISOR},
        )
    else:
        graph.add_edge(GENERATE, END)

    return graph.compile()


# Compiled graphs are reused; building one per request re-creates every closure.
_cache: dict[bool, Any] = {}


def get_graph(with_critic: bool = True, settings: Optional[Settings] = None):
    if with_critic not in _cache:
        _cache[with_critic] = build_graph(settings=settings, with_critic=with_critic)
    return _cache[with_critic]


def clear_graph_cache() -> None:
    _cache.clear()


def _run_config(settings: Settings, callbacks: Optional[list] = None) -> dict:
    """Runtime config: the recursion ceiling plus any tracing callbacks (F12)."""
    config: dict[str, Any] = {"recursion_limit": settings.recursion_limit}
    if callbacks:
        config["callbacks"] = callbacks
    return config


def run(
    question: str,
    memory_context: Optional[list[str]] = None,
    with_critic: bool = True,
    settings: Optional[Settings] = None,
    callbacks: Optional[list] = None,
) -> AgentState:
    """Run one question through the graph and return the final state.

    Never raises on graph exhaustion - a recursion-limit hit comes back as a
    partial answer with the reason recorded in `steps`.
    """
    s = settings or get_settings()
    app = get_graph(with_critic=with_critic, settings=s)
    initial = new_state(question, memory_context=memory_context)

    try:
        return app.invoke(initial, config=_run_config(s, callbacks))
    except GraphRecursionError:
        return {
            **initial,
            "answer": (
                "The agent team hit its step limit before it could verify an answer. "
                "This usually means the question needs more specialist calls than the "
                f"budget of {s.recursion_limit} steps allows - try asking one part at a time."
            ),
            "steps": initial["steps"] + [f"ABORTED (recursion limit {s.recursion_limit})"],
            "approved": False,
        }


def stream(
    question: str,
    memory_context: Optional[list[str]] = None,
    with_critic: bool = True,
    settings: Optional[Settings] = None,
    callbacks: Optional[list] = None,
) -> Iterator[tuple[str, dict]]:
    """Yield `(node_name, node_output)` as each node completes.

    This is what makes the frontend's live trace possible (F13).
    """
    s = settings or get_settings()
    app = get_graph(with_critic=with_critic, settings=s)
    initial = new_state(question, memory_context=memory_context)

    try:
        for chunk in app.stream(initial, config=_run_config(s, callbacks)):
            yield from chunk.items()
    except GraphRecursionError:
        yield "aborted", {
            "answer": (
                f"Stopped after the {s.recursion_limit}-step limit without a verified answer."
            ),
            "steps": [f"ABORTED (recursion limit {s.recursion_limit})"],
        }


def describe_graph() -> str:
    """Mermaid source for the README diagram."""
    return """flowchart TD
    Q([Question]) --> K
    M[(Long-term memory<br/>past Q/A turns)] -.recalled turns.-> K
    K[Condense<br/><i>resolve follow-up refs</i>] --> S
    S{{Supervisor / Router<br/><i>picks the next agent</i>}}
    S -->|retriever| R[Retriever<br/><i>RAG over docs</i>]
    S -->|web| W[Web<br/><i>Tavily search</i>]
    S -->|data| D[Data<br/><i>text-to-SQL, read-only</i>]
    S -->|code| C[Code<br/><i>sandboxed Python</i>]
    R --> S
    W --> S
    D --> S
    C --> S
    S -->|finish| G[Generate answer]
    G --> V{{Critic / Verifier<br/><i>grounded? correct?</i>}}
    V -->|approved| E([Answer + sources])
    V -->|revise| S
    E -.write turn.-> M"""


if __name__ == "__main__":  # quick manual run: python -m app.graph "your question"
    import sys

    q = " ".join(sys.argv[1:]) or "How many customers churned in Q3 2025, and why?"
    final = run(q)
    print(f"\nQ: {q}\n")
    print("Trace:")
    for step in final["steps"]:
        print(f"  - {step}")
    print(f"\nApproved: {final.get('approved')}  Revisions: {final.get('revisions')}")
    print(f"\nA: {final['answer']}")
