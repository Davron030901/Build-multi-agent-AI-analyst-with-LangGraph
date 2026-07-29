"""F5 - Data agent (text-to-SQL).

Flow: schema + question -> LLM writes SQL -> guard validates -> read-only
execution -> `"<sql>\\n-> <result>"` into `sql_result`.

The spec asks for `assert sql.startswith("select")`. A bare assert is not enough
in practice, so this agent hardens it three ways:

* `app.sql_guard.validate_select` catches fenced output, chained statements,
  comment-hidden keywords and non-SELECT verbs (see that module).
* `app.db` executes through a `mode=ro` connection, so a bypass still cannot write.
* On rejection or a SQL error the agent **retries once**, feeding the exact
  error back to the model. Spec: "Reject/retry on non-SELECT output."
"""

from __future__ import annotations

from typing import Optional

from app.config import Settings, get_settings
from app.db import get_schema, run_select
from app.llm import get_llm
from app.sql_guard import SqlGuardError, strip_sql
from app.state import AgentState, Source, original_question_note, target_question

MAX_ATTEMPTS = 2

SQL_PROMPT = """You are a SQL analyst. Write ONE SQLite query that answers the question.

Database schema (with 3 sample rows per table so you can see value formats):
{schema}

Question: {question}
{context}
Rules:
- Answer EXACTLY the question above and nothing else. If it asks "how many X",
  return the total count of X - do not add a GROUP BY that splits it into
  categories, because the caller will read the first bucket as the total.
- Output ONLY the SQL. No prose, no explanation, no markdown fences.
- Exactly one statement. No semicolon at the end.
- SELECT queries only. Never INSERT, UPDATE, DELETE, DROP, ALTER or PRAGMA.
- Dates are ISO strings ('YYYY-MM-DD'); compare them with BETWEEN or >= / <=.
- An active customer is one where churn_date IS NULL.
- A churned customer is one where churn_date IS NOT NULL.
- Quarters: Q1 = Jan-Mar, Q2 = Apr-Jun, Q3 = Jul-Sep, Q4 = Oct-Dec.
- Prefer an aggregate (COUNT/SUM/AVG) over returning raw rows when the question
  asks "how many", "how much", "what is the average", or similar.
"""

RETRY_PROMPT = """That query was rejected.

Query you wrote:
{sql}

Error:
{error}

Write a corrected single SQLite SELECT statement. Output ONLY the SQL."""


def data_agent(state: AgentState, settings: Optional[Settings] = None) -> dict:
    """Answer a numeric/aggregate question by querying the company database."""
    s = settings or get_settings()
    # The sub-task the supervisor delegated, not the whole multi-part question:
    # asked for a total on a "how many X, and why?" question, the agent would
    # otherwise write a GROUP BY and return one bucket's count as the answer.
    question = target_question(state)

    try:
        schema = get_schema(s)
    except Exception as exc:  # noqa: BLE001 - missing DB must not kill the graph
        return {"steps": state["steps"] + [f"data(error: {type(exc).__name__})"]}

    llm = get_llm(temperature=0, settings=s)

    messages: list = [
        (
            "human",
            SQL_PROMPT.format(
                schema=schema,
                question=question,
                context=original_question_note(state),
            ),
        )
    ]
    last_error = ""
    sql = ""

    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw = llm.invoke(messages).content
        sql = strip_sql(raw if isinstance(raw, str) else str(raw))

        try:
            clean_sql, result = run_select(sql, settings=s)
        except SqlGuardError as exc:
            # Rejected by the read-only guard, or SQLite refused it.
            last_error = str(exc)
            if attempt < MAX_ATTEMPTS:
                messages.append(("ai", sql))
                messages.append(("human", RETRY_PROMPT.format(sql=sql, error=last_error)))
                continue
            break
        except Exception as exc:  # noqa: BLE001 - malformed SQL, unknown column, ...
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < MAX_ATTEMPTS:
                messages.append(("ai", sql))
                messages.append(("human", RETRY_PROMPT.format(sql=sql, error=last_error)))
                continue
            break

        # --- success ------------------------------------------------------
        note = "" if attempt == 1 else f" (succeeded on attempt {attempt})"
        # Label the block with the sub-question it answers, and APPEND rather
        # than replace. A two-part question ("how many active customers, and
        # what is their MRR?") delegates two separate SQL hops; returning a bare
        # string would let the second silently overwrite the first, and the
        # answer would be missing half the question with nothing to show why.
        header = f"-- answering: {question}\n" if state.get("subtask") else ""
        block = f"{header}{clean_sql}\n-> {result}"
        previous = state.get("sql_result")
        combined = f"{previous}\n\n{block}" if previous else block

        return {
            "sql_result": combined,
            "sources": list(state.get("sources") or []) + [
                Source(kind="sql", title="company.db (read-only)", ref=clean_sql)
            ],
            "steps": state["steps"] + [f"data(sql){note}"],
        }

    # --- both attempts failed --------------------------------------------
    # Report the failure into state instead of raising: the critic must be able
    # to see that the numeric evidence is missing and refuse to approve a
    # fabricated number.
    return {
        "sql_result": f"{sql}\n-> QUERY FAILED after {MAX_ATTEMPTS} attempts: {last_error}",
        "steps": state["steps"] + ["data(sql failed)"],
    }
