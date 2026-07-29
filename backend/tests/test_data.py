"""F5 - data agent, tested in isolation.

Ground truth is computed from the seeded database rather than hardcoded, so the
assertions stay true if the seed is ever regenerated.
"""

from __future__ import annotations

import pytest

from app.agents.data import data_agent
from app.db import get_schema, run_select, scalar
from app.sql_guard import SqlGuardError
from app.state import new_state

Q3_2025 = ("2025-07-01", "2025-09-30")


@pytest.fixture(scope="module")
def truth(seeded_db):
    """Facts the agent's answers are checked against."""
    return {
        "total_customers": scalar("SELECT COUNT(*) FROM customers"),
        "active": scalar("SELECT COUNT(*) FROM customers WHERE churn_date IS NULL"),
        "q3_churn": scalar(
            f"SELECT COUNT(*) FROM customers WHERE churn_date "
            f"BETWEEN '{Q3_2025[0]}' AND '{Q3_2025[1]}'"
        ),
        "top_q3_reason": scalar(
            f"SELECT churn_reason FROM customers WHERE churn_date "
            f"BETWEEN '{Q3_2025[0]}' AND '{Q3_2025[1]}' "
            f"GROUP BY churn_reason ORDER BY COUNT(*) DESC LIMIT 1"
        ),
    }


# --------------------------------------------------------------------------- #
# Database layer (offline - no LLM)                                            #
# --------------------------------------------------------------------------- #
def test_schema_includes_all_tables_and_sample_rows(seeded_db):
    schema = get_schema()
    for table in ("customers", "orders", "support_tickets", "onboarding"):
        assert f"CREATE TABLE {table}" in schema
    assert "sample rows" in schema, "sample rows help the LLM match value formats"


def test_connection_is_read_only(seeded_db):
    """Defence layer 2: even bypassing the guard, SQLite refuses to write."""
    from sqlalchemy import text

    from app.db import get_engine

    engine = get_engine()
    with engine.connect() as conn, pytest.raises(Exception) as exc:
        conn.execute(text("CREATE TABLE should_not_exist (id INT)"))
    assert "readonly" in str(exc.value).lower() or "read-only" in str(exc.value).lower()


def test_run_select_rejects_a_write(seeded_db):
    with pytest.raises(SqlGuardError):
        run_select("DROP TABLE customers")
    # and the table is still there
    assert scalar("SELECT COUNT(*) FROM customers") > 0


def test_run_select_formats_results(seeded_db, truth):
    sql, result = run_select("SELECT COUNT(*) AS n FROM customers")
    assert sql == "SELECT COUNT(*) AS n FROM customers"
    assert str(truth["total_customers"]) in result


def test_large_result_sets_are_truncated(seeded_db):
    _sql, result = run_select("SELECT * FROM orders")
    assert "truncated" in result


# --------------------------------------------------------------------------- #
# Agent (live - the LLM writes the SQL)                                        #
# --------------------------------------------------------------------------- #
@pytest.mark.live
def test_how_many_question_returns_the_correct_number(seeded_db, truth):
    """The graded 'Done when': a 'how many' question returns the right number."""
    out = data_agent(new_state("How many customers churned in Q3 2025?"))

    assert out.get("sql_result"), "no SQL result produced"
    assert "QUERY FAILED" not in out["sql_result"]
    assert "data(sql)" in " ".join(out["steps"])

    sql, _, result = out["sql_result"].partition("\n-> ")
    assert sql.lower().lstrip().startswith(("select", "with"))
    assert str(truth["q3_churn"]) in result, (
        f"expected {truth['q3_churn']} in:\n{out['sql_result']}"
    )


@pytest.mark.live
def test_active_customer_count_is_correct(seeded_db, truth):
    out = data_agent(new_state("How many active customers do we currently have?"))
    assert str(truth["active"]) in out["sql_result"]


@pytest.mark.live
def test_group_by_question_finds_the_top_reason(seeded_db, truth):
    out = data_agent(
        new_state("What was the most common churn reason in Q3 2025, and how many accounts?")
    )
    assert truth["top_q3_reason"] in out["sql_result"]


@pytest.mark.live
def test_sql_is_attached_as_a_source(seeded_db):
    out = data_agent(new_state("How many customers are on the Enterprise plan?"))
    sql_sources = [s for s in out.get("sources", []) if s["kind"] == "sql"]
    assert sql_sources, "the executed SQL must be attached for auditability"
    assert sql_sources[0]["ref"].lower().lstrip().startswith(("select", "with"))


def test_missing_database_does_not_raise(monkeypatch):
    import app.agents.data as mod

    def boom(*_a, **_kw):
        raise FileNotFoundError("no db")

    monkeypatch.setattr(mod, "get_schema", boom)
    out = data_agent(new_state("how many customers?"))
    assert "data(error: FileNotFoundError)" in out["steps"]
