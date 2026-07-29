"""F12 - Langfuse observability.

This layer had no tests, which is exactly how a graded feature ends up
"configured" and recording nothing. These run offline: they never contact
Langfuse, they check that the wiring behaves correctly with and without keys.
"""

from __future__ import annotations

import dataclasses

import pytest

import app.tracing as tracing
from app.tracing import _load_callback_handler, flush, get_callbacks


@pytest.fixture(autouse=True)
def _reset_warned():
    """The module suppresses repeat warnings; reset it between tests."""
    tracing._warned = False
    yield
    tracing._warned = False


@pytest.fixture
def with_keys(settings):
    return dataclasses.replace(
        settings,
        langfuse_public_key="pk-lf-00000000-0000-0000-0000-000000000000",
        langfuse_secret_key="sk-lf-00000000-0000-0000-0000-000000000000",
    )


@pytest.fixture
def without_keys(settings):
    return dataclasses.replace(settings, langfuse_public_key="", langfuse_secret_key="")


# --------------------------------------------------------------------------- #
# Import path                                                                  #
# --------------------------------------------------------------------------- #
def test_callback_handler_import_resolves():
    """Guards the v2/v3 import split.

    Langfuse 2.x exposes `langfuse.callback.CallbackHandler`; 3.x moved it to
    `langfuse.langchain`. If neither resolves, tracing silently records nothing,
    so this asserts the loader finds one.
    """
    handler_cls = _load_callback_handler()
    assert handler_cls is not None
    assert "CallbackHandler" in handler_cls.__name__


# --------------------------------------------------------------------------- #
# Enabled                                                                      #
# --------------------------------------------------------------------------- #
def test_returns_a_handler_when_keys_are_present(with_keys):
    callbacks = get_callbacks(session_id="test-session", settings=with_keys)
    assert len(callbacks) == 1, "configured Langfuse produced no handler"
    assert "CallbackHandler" in type(callbacks[0]).__name__


def test_handler_creation_does_not_require_network(with_keys):
    """Building the handler must not block on reaching Langfuse."""
    import time

    start = time.monotonic()
    get_callbacks(settings=with_keys)
    assert (time.monotonic() - start) < 5.0


# --------------------------------------------------------------------------- #
# Disabled — must degrade silently, not loudly                                 #
# --------------------------------------------------------------------------- #
def test_returns_no_handlers_without_keys(without_keys):
    assert get_callbacks(settings=without_keys) == []


def test_missing_keys_is_silent(without_keys, capsys):
    """An unconfigured optional integration is not a problem; say nothing."""
    get_callbacks(settings=without_keys)
    assert capsys.readouterr().err == ""


def test_flush_is_a_no_op_without_keys(without_keys):
    flush(without_keys)  # must not raise


# --------------------------------------------------------------------------- #
# Configured but broken — must be LOUD                                         #
# --------------------------------------------------------------------------- #
def test_broken_handler_warns_on_stderr(with_keys, capsys, monkeypatch):
    """Keys set but the handler fails = silent data loss. It must be visible.

    This is the failure this test exists for: the operator believes every run is
    recorded, and the system keeps answering perfectly while writing nothing.
    """
    def boom():
        raise ImportError("no module named langfuse.langchain")

    monkeypatch.setattr(tracing, "_load_callback_handler", boom)

    callbacks = get_callbacks(settings=with_keys)
    assert callbacks == [], "a broken handler must not be returned"

    err = capsys.readouterr().err
    assert "Langfuse is configured" in err
    assert "NOT be traced" in err


def test_broken_handler_never_breaks_answering(with_keys, monkeypatch):
    """Tracing is an observer. Its failure must not propagate."""
    def boom():
        raise RuntimeError("langfuse exploded")

    monkeypatch.setattr(tracing, "_load_callback_handler", boom)
    assert get_callbacks(settings=with_keys) == []


def test_warning_is_printed_once(with_keys, capsys, monkeypatch):
    """Every graph step calls get_callbacks; the warning must not spam stderr."""
    def boom():
        raise ImportError("nope")

    monkeypatch.setattr(tracing, "_load_callback_handler", boom)

    for _ in range(5):
        get_callbacks(settings=with_keys)

    assert capsys.readouterr().err.count("Langfuse is configured") == 1


# --------------------------------------------------------------------------- #
# Wiring                                                                       #
# --------------------------------------------------------------------------- #
def test_pipeline_attaches_callbacks_to_every_run(monkeypatch, settings):
    """No code path may answer a question untraced.

    `pipeline.ask` is the single entry point precisely so tracing cannot be
    skipped by accident; this asserts it actually passes callbacks through.
    """
    import app.pipeline as pipeline

    seen: dict = {}

    def fake_run(question, **kwargs):
        seen["callbacks"] = kwargs.get("callbacks")
        return {"question": question, "answer": "stub", "steps": [], "sources": [],
                "documents": [], "approved": True, "revisions": 0}

    monkeypatch.setattr(pipeline, "graph_run", fake_run)
    monkeypatch.setattr(pipeline, "recall", lambda *a, **kw: [])
    monkeypatch.setattr(pipeline, "remember", lambda *a, **kw: True)
    monkeypatch.setattr(pipeline, "get_callbacks", lambda **kw: ["SENTINEL"])

    pipeline.ask("anything", settings=settings)
    assert seen["callbacks"] == ["SENTINEL"], "pipeline.ask ran without callbacks"
