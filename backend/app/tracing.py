"""F12 - Langfuse observability.

Returns a LangChain callback handler that traces every graph step, tool call,
token count and cost. Attached to *every* `app.invoke(...)` / `app.stream(...)`
through `app.pipeline`, so no code path is silently untraced.

Optional by design: with no `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` the
handler list is empty and the system runs identically, just unobserved.
"""

from __future__ import annotations

import logging
import sys
from typing import Any, Optional

from app.config import Settings, get_settings

log = logging.getLogger(__name__)

_warned = False


def _quiet_langfuse_media_scanner() -> None:
    """Silence a noisy, harmless Langfuse internal.

    Langfuse scans serialized payloads for `data:...;base64,...` media URIs so
    it can extract attachments. Our traces carry a `data` agent and JSON keyed
    on "data", and the scanner mistakes `"data":` for the start of a data URI,
    then logs a full traceback per span:

        Error parsing base64 data URI
        ValueError: not enough values to unpack (expected 2, got 1)

    The trace itself is unaffected — verified by reading the run back out of
    the Langfuse API — but at three tracebacks per question it buries real
    warnings in the Render log. Only this one logger is quieted, so genuine
    Langfuse errors still surface.
    """
    logging.getLogger("langfuse.media").setLevel(logging.CRITICAL)


def _load_callback_handler():
    """Import Langfuse's LangChain handler across major versions.

    v2 exposes `langfuse.callback.CallbackHandler`; v3 moved it to
    `langfuse.langchain.CallbackHandler`. `requirements.txt` pins v2, but the
    pin is one edit away from changing and the failure mode is the bad kind:
    the import raises, the caller returns no handlers, and the system keeps
    answering perfectly while recording nothing. Supporting both paths costs
    four lines and removes that whole class of surprise.
    """
    try:  # Langfuse 2.x
        from langfuse.callback import CallbackHandler

        return CallbackHandler
    except ImportError:
        pass

    from langfuse.langchain import CallbackHandler  # Langfuse 3.x

    return CallbackHandler


def get_callbacks(
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    tags: Optional[list[str]] = None,
    settings: Optional[Settings] = None,
) -> list[Any]:
    """Callback handlers for one run. Empty list when Langfuse is not configured.

    `session_id` groups the turns of one conversation into a single Langfuse
    session, which is what makes a multi-turn trace readable.
    """
    global _warned
    s = settings or get_settings()

    if not s.has_langfuse:
        if not _warned:
            log.info("Langfuse not configured - tracing disabled (F12 optional).")
            _warned = True
        return []

    try:
        _quiet_langfuse_media_scanner()
        handler_cls = _load_callback_handler()
        handler = handler_cls(
            public_key=s.langfuse_public_key,
            secret_key=s.langfuse_secret_key,
            host=s.langfuse_host,
            session_id=session_id,
            user_id=user_id,
            tags=tags or ["multi-agent-analyst"],
        )
        return [handler]
    except Exception as exc:  # noqa: BLE001 - tracing must never break answering
        # Keys ARE configured, so the operator believes runs are being recorded.
        # Failing quietly here would mean losing every trace while the system
        # looks healthy, so this goes to stderr as well as the logger — an
        # unconfigured logger is the normal case and would swallow it entirely.
        if not _warned:
            message = (
                f"Langfuse is configured but its handler could not be created "
                f"({type(exc).__name__}: {exc}). Runs will NOT be traced. "
                f"Check LANGFUSE_HOST and the installed langfuse version."
            )
            log.warning(message)
            print(f"WARNING: {message}", file=sys.stderr)
            _warned = True
        return []


def flush(settings: Optional[Settings] = None) -> None:
    """Force-send buffered events.

    Langfuse batches in a background thread. Short-lived processes (the eval
    harness, a Colab cell, a serverless invocation) exit before the batch is
    sent, so traces silently never appear. Always flush before exit.
    """
    s = settings or get_settings()
    if not s.has_langfuse:
        return
    try:
        from langfuse import Langfuse

        Langfuse(
            public_key=s.langfuse_public_key,
            secret_key=s.langfuse_secret_key,
            host=s.langfuse_host,
        ).flush()
    except Exception:  # noqa: BLE001
        pass
