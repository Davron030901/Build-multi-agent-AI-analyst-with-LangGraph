"""F5 - read-only guard. Offline, and the highest-value test in the suite.

If this file passes, no model-written string can reach the database as anything
other than a single read-only SELECT.
"""

from __future__ import annotations

import pytest

from app.sql_guard import SqlGuardError, is_safe_select, strip_sql, validate_select

# --------------------------------------------------------------------------- #
# Queries that MUST be allowed                                                 #
# --------------------------------------------------------------------------- #
ALLOWED = [
    "SELECT COUNT(*) FROM customers",
    "select count(*) from customers where churn_date is not null",
    "SELECT industry, COUNT(*) FROM customers GROUP BY industry ORDER BY 2 DESC",
    # CTE resolving to a SELECT
    "WITH q3 AS (SELECT * FROM customers WHERE churn_date BETWEEN '2025-07-01' AND '2025-09-30') "
    "SELECT churn_reason, COUNT(*) FROM q3 GROUP BY churn_reason",
    # a join with a date filter
    "SELECT c.company_name, SUM(o.amount) FROM customers c "
    "JOIN orders o ON o.customer_id = c.customer_id "
    "WHERE o.order_date >= '2025-01-01' GROUP BY c.company_name",
    # a string literal that merely *contains* a scary word
    "SELECT * FROM customers WHERE company_name = 'Drop Anchor Trading'",
]


@pytest.mark.parametrize("sql", ALLOWED)
def test_allows_read_only_selects(sql):
    assert is_safe_select(sql), f"should have been allowed: {sql}"


# --------------------------------------------------------------------------- #
# Queries that MUST be rejected                                                #
# --------------------------------------------------------------------------- #
BLOCKED = [
    # plain writes
    ("DROP TABLE customers", "drop"),
    ("DELETE FROM customers", "delete"),
    ("UPDATE customers SET mrr = 0", "update"),
    ("INSERT INTO customers VALUES (1)", "insert"),
    ("ALTER TABLE customers ADD COLUMN x TEXT", "alter"),
    ("CREATE TABLE evil (id INT)", "create"),
    ("TRUNCATE TABLE orders", "truncate"),
    # the classic bypass of a naive startswith("select") check
    ("SELECT 1; DROP TABLE customers", "chained statement"),
    ("SELECT 1;DELETE FROM orders", "chained statement"),
    # hidden behind a comment
    ("SELECT 1 /* */ ; DROP TABLE customers", "comment-hidden chain"),
    ("SELECT 1 -- \nDROP TABLE customers", "comment-hidden write"),
    # filesystem / db-level statements
    ("ATTACH DATABASE 'evil.db' AS e", "attach"),
    ("PRAGMA writable_schema = 1", "pragma"),
    ("VACUUM", "vacuum"),
    # not a query at all
    ("", "empty"),
    ("I cannot answer that question.", "prose"),
    # a CTE that does not resolve to a SELECT
    ("WITH x AS (VALUES (1)) DELETE FROM customers", "cte write"),
]


@pytest.mark.parametrize("sql,label", BLOCKED)
def test_blocks_everything_that_is_not_a_single_select(sql, label):
    assert not is_safe_select(sql), f"should have been blocked ({label}): {sql!r}"
    with pytest.raises(SqlGuardError):
        validate_select(sql)


# --------------------------------------------------------------------------- #
# Cleaning LLM output                                                          #
# --------------------------------------------------------------------------- #
def test_strips_markdown_fences():
    raw = "```sql\nSELECT COUNT(*) FROM customers;\n```"
    assert strip_sql(raw) == "SELECT COUNT(*) FROM customers"


def test_strips_sql_label_and_trailing_semicolon():
    assert strip_sql("SQL: SELECT 1;") == "SELECT 1"


def test_validate_returns_clean_sql():
    assert validate_select("```sql\nSELECT 1;\n```") == "SELECT 1"


def test_error_message_names_the_offending_verb():
    with pytest.raises(SqlGuardError, match="DROP"):
        validate_select("DROP TABLE customers")
