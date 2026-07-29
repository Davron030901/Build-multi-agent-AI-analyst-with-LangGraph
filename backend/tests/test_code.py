"""F6 - code agent, tested in isolation."""

from __future__ import annotations

import pytest

from app.agents.code import code_agent
from app.state import new_state


@pytest.mark.live
def test_computes_correct_math():
    """The graded 'Done when': a math question returns the correct computed answer."""
    out = code_agent(
        new_state("What is the compound annual growth rate if revenue goes from 120000 to 187500 over 3 years? Give it as a percentage.")
    )
    result = out["code_result"]
    assert "ERROR" not in result and "TIMEOUT" not in result
    # (187500/120000)^(1/3) - 1 = 0.160399... -> 16.04%
    assert "16.0" in result, result
    assert "code" in " ".join(out["steps"])


@pytest.mark.live
def test_aggregation_over_a_list():
    out = code_agent(
        new_state(
            "Given the monthly values 4200, 3900, 4550, 5100, 4800 and 5300, "
            "what is the mean and the standard deviation (population)?"
        )
    )
    result = out["code_result"]
    assert "ERROR" not in result
    # mean = 4641.666...
    assert "4641" in result or "4642" in result or "4,641" in result, result


@pytest.mark.live
def test_uses_sql_evidence_when_present():
    """SQL -> code multi-hop: the code agent must compute over the retrieved numbers."""
    state = new_state("What percentage of our 140 customers is that?")
    state["sql_result"] = "SELECT COUNT(*) FROM customers WHERE churn_date IS NOT NULL\n-> 49"
    out = code_agent(state)
    result = out["code_result"]
    assert "ERROR" not in result
    # 49 / 140 = 35%
    assert "35" in result, result


@pytest.mark.live
def test_attaches_the_executed_code_as_a_source():
    out = code_agent(new_state("What is 17 factorial?"))
    code_sources = [s for s in out.get("sources", []) if s["kind"] == "code"]
    assert code_sources, "the executed code must be attached for auditability"
    assert "print" in code_sources[0]["ref"]


@pytest.mark.live
def test_factorial_is_exact():
    out = code_agent(new_state("What is 17 factorial? Print just the number."))
    assert "355687428096000" in out["code_result"]


def test_timeout_is_reported_not_hung(monkeypatch, settings):
    """An infinite loop from the model hits the cap and reports, it does not hang."""
    import app.agents.code as mod

    class FakeLLM:
        def invoke(self, _messages):
            class R:
                content = "while True:\n    pass"

            return R()

    monkeypatch.setattr(mod, "get_llm", lambda **_kw: FakeLLM())
    import dataclasses

    fast = dataclasses.replace(settings, code_timeout_s=3)

    out = code_agent(new_state("loop forever"), settings=fast)
    assert "TIMEOUT" in out["code_result"]
    assert any("timeout" in step for step in out["steps"])


def test_dangerous_code_is_refused(monkeypatch, settings):
    """Model output that tries to touch the network never runs."""
    import app.agents.code as mod

    class FakeLLM:
        def invoke(self, _messages):
            class R:
                content = "import socket\nprint(socket.gethostname())"

            return R()

    monkeypatch.setattr(mod, "get_llm", lambda **_kw: FakeLLM())
    out = code_agent(new_state("get the hostname"), settings=settings)
    assert "REFUSED" in out["code_result"]
    assert "code(refused by sandbox)" in out["steps"]
