"""Shared pytest fixtures.

Two classes of test:

* **offline** - pure logic (SQL guard, sandbox, state, config, routing rules).
  No network, no keys, no cost. These run in CI.
* **live** (`@pytest.mark.live`) - hits a real LLM / embeddings / Tavily. Skipped
  automatically when the relevant key is absent, so `pytest` never fails purely
  because someone has not configured a provider.

Run offline only:  pytest -m "not live"
Run everything:    pytest
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.state import new_state  # noqa: E402


@pytest.fixture(scope="session")
def settings():
    return get_settings()


@pytest.fixture(scope="session")
def has_llm(settings) -> bool:
    return bool(settings.llm_key)


@pytest.fixture(autouse=True)
def _skip_live_without_keys(request, settings):
    """Skip @pytest.mark.live tests when no LLM key is configured."""
    if request.node.get_closest_marker("live") and not settings.llm_key:
        pytest.skip(f"no {settings.llm_key_name} configured - skipping live test")


@pytest.fixture
def state():
    """Factory for a fresh AgentState."""
    return new_state


@pytest.fixture(scope="session")
def seeded_db(settings):
    """Guarantee the SQLite database exists before data-agent tests run."""
    if not Path(settings.sqlite_path).exists():
        from ingestion.seed_db import seed

        seed(quiet=True)
    return Path(settings.sqlite_path)
