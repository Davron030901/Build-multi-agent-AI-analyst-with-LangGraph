"""F5 - Read-only SQL guard.

Layer 1 of two. This module statically rejects anything that is not a single
read-only `SELECT` (or a CTE that resolves to one) *before* it reaches the
database. Layer 2 is the connection itself, opened with SQLite's `mode=ro` URI
so a bypass here still cannot write (see `app/db.py`).

Two independent layers matter because the input is model-written text: a prompt
injection in a retrieved document could talk the LLM into emitting `DROP TABLE`,
and a single `startswith("select")` check is trivially defeated by
`SELECT 1; DROP TABLE customers`.
"""

from __future__ import annotations

import re

# Statement types that write, change schema, or touch the filesystem.
FORBIDDEN_KEYWORDS = frozenset(
    {
        "insert", "update", "delete", "drop", "alter", "create", "replace",
        "truncate", "attach", "detach", "vacuum", "reindex", "grant", "revoke",
        "commit", "rollback", "begin", "savepoint", "analyze", "upsert",
    }
)

# `PRAGMA` is read-only in some forms and destructive in others; ban it outright.
FORBIDDEN_PREFIXES = ("pragma",)

_FENCE_RE = re.compile(r"^\s*```(?:sql|sqlite)?\s*|\s*```\s*$", re.IGNORECASE | re.MULTILINE)
_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_STRING_RE = re.compile(r"'(?:[^']|'')*'")


class SqlGuardError(ValueError):
    """Raised when a candidate query is not a safe, single read-only SELECT."""


def strip_sql(raw: str) -> str:
    """Pull a bare SQL statement out of whatever the LLM produced.

    Handles ```sql fences, a leading "SQL:" label, and trailing prose/semicolons.
    """
    text = (raw or "").strip()
    text = _FENCE_RE.sub("", text).strip()
    text = re.sub(r"^(sql|query)\s*[:=]\s*", "", text, flags=re.IGNORECASE).strip()
    return text.rstrip().rstrip(";").strip()


def _scrub(sql: str) -> str:
    """Remove comments and string literals so keyword checks can't be fooled.

    A literal like `'-- drop'` must not trip the keyword scan, and a comment like
    `/* */ DROP` must not hide one.
    """
    text = _BLOCK_COMMENT_RE.sub(" ", sql)
    text = _LINE_COMMENT_RE.sub(" ", text)
    text = _STRING_RE.sub("''", text)
    return text


def validate_select(raw: str) -> str:
    """Return a cleaned, verified single read-only SELECT, or raise SqlGuardError."""
    sql = strip_sql(raw)
    if not sql:
        raise SqlGuardError("The model returned an empty query.")

    scrubbed = _scrub(sql)

    # --- one statement only -------------------------------------------------
    # After stripping the trailing semicolon, any remaining `;` means the model
    # tried to chain statements (`SELECT 1; DROP TABLE customers`).
    if ";" in scrubbed.rstrip().rstrip(";"):
        raise SqlGuardError(
            "Multiple SQL statements are not allowed - exactly one SELECT, no semicolons."
        )

    lowered = scrubbed.lower().lstrip()

    # --- must be a read statement ------------------------------------------
    if not lowered.startswith(("select", "with")):
        first = (lowered.split() or ["(empty)"])[0]
        raise SqlGuardError(
            f"Only SELECT queries are permitted; this one starts with '{first.upper()}'."
        )

    for prefix in FORBIDDEN_PREFIXES:
        if lowered.startswith(prefix):
            raise SqlGuardError(f"'{prefix.upper()}' statements are not permitted.")

    # A `WITH` CTE is only safe if it actually resolves to a SELECT.
    if lowered.startswith("with") and not re.search(r"\bselect\b", lowered):
        raise SqlGuardError("A WITH clause must resolve to a SELECT.")

    # --- no write keywords anywhere ----------------------------------------
    tokens = set(re.findall(r"[a-z_]+", lowered))
    hits = sorted(tokens & FORBIDDEN_KEYWORDS)
    if hits:
        raise SqlGuardError(
            f"Query contains forbidden keyword(s): {', '.join(k.upper() for k in hits)}. "
            f"The data agent has read-only access."
        )

    return sql


def is_safe_select(raw: str) -> bool:
    """Boolean form of `validate_select`, for tests and quick checks."""
    try:
        validate_select(raw)
        return True
    except SqlGuardError:
        return False
