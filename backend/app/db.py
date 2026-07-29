"""F5 - Read-only access to the company SQLite database.

Layer 2 of the read-only defence. The engine is opened through SQLite's
`file:...?mode=ro` URI, which makes writes fail at the driver level even if a
malicious or malformed query slips past `app.sql_guard`. That is the closest
SQLite equivalent of the spec's "read-only DB user".

`run_select()` is the only execution path, and it always calls the guard first.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from app.config import ConfigError, Settings, get_settings
from app.sql_guard import SqlGuardError, validate_select

# Cap rows returned to the LLM. A `SELECT *` over orders would otherwise blow
# the context window and cost money for no benefit.
MAX_ROWS = 50
MAX_CELL_CHARS = 200


def _readonly_uri(path: Path) -> str:
    """Build a SQLAlchemy URL that opens the file read-only.

    Windows paths contain backslashes and a drive colon, both of which must be
    percent-encoded inside the `file:` URI.
    """
    posix = path.resolve().as_posix()  # C:/Users/.../company.db
    return f"sqlite:///file:{quote(posix, safe='/')}?mode=ro&uri=true"


@lru_cache(maxsize=2)
def _engine_for(uri: str) -> Engine:
    return create_engine(uri, future=True)


def get_engine(settings: Settings | None = None) -> Engine:
    """Read-only SQLAlchemy engine over the seeded SQLite file."""
    s = settings or get_settings()
    path = Path(s.sqlite_path)
    if not path.exists():
        raise ConfigError(
            f"Database not found at {path}.\n"
            f"  Seed it first:  python -m ingestion.seed_db"
        )
    return _engine_for(_readonly_uri(path))


@lru_cache(maxsize=1)
def _schema_cache(uri: str) -> str:
    """CREATE TABLE statements plus 3 sample rows per table.

    The sample rows matter: without them the LLM guesses at value formats and
    writes `WHERE industry = 'retail'` against data stored as `'Retail'`.
    """
    engine = _engine_for(uri)
    parts: list[str] = []
    with engine.connect() as conn:
        tables = conn.execute(
            text("SELECT name, sql FROM sqlite_master WHERE type='table' "
                 "AND name NOT LIKE 'sqlite_%' ORDER BY name")
        ).fetchall()

        for name, ddl in tables:
            parts.append(f"{ddl};")
            rows = conn.execute(text(f"SELECT * FROM {name} LIMIT 3")).fetchall()
            if rows:
                cols = list(rows[0]._mapping.keys())
                parts.append(f"/* 3 sample rows from {name}:")
                parts.append("   " + " | ".join(cols))
                for row in rows:
                    values = ["NULL" if v is None else str(v) for v in row]
                    parts.append("   " + " | ".join(values))
                parts.append("*/")
            parts.append("")

    return "\n".join(parts).strip()


def get_schema(settings: Settings | None = None) -> str:
    """Schema text handed to the LLM when it writes SQL."""
    s = settings or get_settings()
    get_engine(s)  # existence check with the friendly error
    return _schema_cache(_readonly_uri(Path(s.sqlite_path)))


def _format_rows(columns: list[str], rows: list[tuple]) -> str:
    """Compact, LLM-readable table. Truncates wide cells and long result sets."""
    if not rows:
        return "(0 rows)"

    def cell(value: Any) -> str:
        s = "NULL" if value is None else str(value)
        return s[: MAX_CELL_CHARS] + "..." if len(s) > MAX_CELL_CHARS else s

    shown = rows[:MAX_ROWS]
    lines = [" | ".join(columns), "-+-".join("-" * len(c) for c in columns)]
    lines.extend(" | ".join(cell(v) for v in row) for row in shown)
    if len(rows) > MAX_ROWS:
        lines.append(f"... ({len(rows) - MAX_ROWS} more rows truncated; {len(rows)} total)")
    else:
        lines.append(f"({len(rows)} row{'s' if len(rows) != 1 else ''})")
    return "\n".join(lines)


def run_select(raw_sql: str, settings: Settings | None = None) -> tuple[str, str]:
    """Validate then execute a read-only query.

    Returns `(clean_sql, formatted_result)`.
    Raises `SqlGuardError` if the query is not a safe single SELECT.
    """
    sql = validate_select(raw_sql)  # layer 1 - raises before touching the DB
    engine = get_engine(settings)  # layer 2 - mode=ro connection

    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = result.fetchall()
    except OperationalError as exc:
        # A write that somehow reached the driver surfaces here as
        # "attempt to write a readonly database" - report it plainly.
        raise SqlGuardError(f"SQLite rejected the query: {exc.orig}") from exc

    return sql, _format_rows(columns, [tuple(r) for r in rows])


def scalar(sql: str, settings: Settings | None = None) -> Optional[Any]:
    """Run a guarded SELECT and return the first cell - used by the eval harness."""
    validate_select(sql)
    engine = get_engine(settings)
    with engine.connect() as conn:
        row = conn.execute(text(sql)).fetchone()
    return None if row is None else row[0]


def reset_engines() -> None:
    """Drop cached engines and schema text (used by tests)."""
    _engine_for.cache_clear()
    _schema_cache.cache_clear()
