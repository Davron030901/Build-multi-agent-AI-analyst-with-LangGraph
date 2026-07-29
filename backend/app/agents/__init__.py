"""One module per agent node.

Specialists : retriever (F3), web (F4), data (F5), code (F6)
Orchestration: supervisor (F7), critic (F8), generate (answer drafting)

Every node has the same signature - `(state: AgentState) -> dict` - so each one
is callable and testable in complete isolation from the graph.
"""
