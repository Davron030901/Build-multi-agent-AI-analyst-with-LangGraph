"""F13 - FastAPI backend with Server-Sent Events streaming.

Endpoints
---------
GET  /health          liveness + which optional integrations are configured
GET  /api/config      what the UI should show (does the backend have a web agent?)
POST /api/ask         non-streaming answer (used by tests and simple clients)
POST /api/ask/stream  SSE stream of graph steps, then the final answer
POST /api/session/clear   drop one session's long-term memory

SSE rather than websockets: it is one-directional (server -> client), survives
proxies, needs no connection upgrade, and works on Render's free tier and
Vercel's edge network without special configuration.

Every event is a JSON object with a `type` discriminator so the frontend can
render each kind without guessing:

    {"type": "step",   "node": "data",   "label": "data(sql)", "detail": "..."}
    {"type": "answer", "answer": "...", "sources": [...], "approved": true}
    {"type": "error",  "message": "..."}
    {"type": "done"}
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncIterator, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.config import ConfigError, get_settings
from app.memory import DEFAULT_SESSION, clear_session
from app.pipeline import ask, ask_stream

log = logging.getLogger(__name__)

app = FastAPI(
    title="Multi-Agent AI Analyst",
    version="1.0.0",
    description="A supervisor-led team of agents: documents, web, SQL and code, with a critic.",
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins,
    # Matched in addition to the list above, so Vercel preview deployments -
    # each on its own random subdomain - are not locked out by an origin list
    # that can only ever name the production URL. `None` disables it.
    allow_origin_regex=_settings.cors_origin_regex or None,
    allow_credentials=False,  # no cookies are used; keeps '*' origins legal
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# Schemas                                                                      #
# --------------------------------------------------------------------------- #
class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(default=DEFAULT_SESSION, max_length=128)
    with_critic: bool = True
    use_memory: bool = True


class SessionRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)


# --------------------------------------------------------------------------- #
# Meta                                                                         #
# --------------------------------------------------------------------------- #
@app.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "provider": s.provider,
        "model": s.chat_model,
        "llm_key_present": bool(s.llm_key),
        "web_search": s.has_tavily,
        "tracing": s.has_langfuse,
    }


@app.get("/api/config")
def config() -> dict:
    """What the UI needs to know about this backend's capabilities."""
    s = get_settings()
    return {
        "agents": ["retriever", "web", "data", "code"] if s.has_tavily
        else ["retriever", "data", "code"],
        "web_search_enabled": s.has_tavily,
        "tracing_enabled": s.has_langfuse,
        "max_revisions": s.max_revisions,
        "model": s.chat_model,
    }


# --------------------------------------------------------------------------- #
# Ask (non-streaming)                                                          #
# --------------------------------------------------------------------------- #
@app.post("/api/ask")
async def ask_endpoint(request: AskRequest) -> dict:
    try:
        # The graph is synchronous and CPU/IO-bound on network calls; running it
        # in a worker thread keeps the event loop free for other requests.
        result = await asyncio.to_thread(
            ask,
            request.question,
            session_id=request.session_id,
            with_critic=request.with_critic,
            use_memory=request.use_memory,
        )
        return result.to_dict()
    except ConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        log.exception("ask failed")
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc


# --------------------------------------------------------------------------- #
# Ask (SSE stream)                                                             #
# --------------------------------------------------------------------------- #
# Human-readable label per node, shown in the live trace.
NODE_LABELS = {
    "condense": "Resolving follow-up against memory",
    "memory": "Recalling past turns",
    "supervisor": "Supervisor routing",
    "retriever": "Searching internal documents",
    "web": "Searching the web",
    "data": "Querying the database",
    "code": "Running Python",
    "generate": "Drafting the answer",
    "critic": "Verifying the answer",
    "aborted": "Stopped at the step limit",
}


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _detail_for(node: str, output: dict) -> Optional[str]:
    """The one line worth showing the user for this node."""
    if node == "supervisor":
        return output.get("plan")
    if node == "data":
        return output.get("sql_result")
    if node == "code":
        return output.get("code_result")
    if node in {"retriever", "web"}:
        docs = output.get("documents")
        return f"{len(docs)} evidence chunk(s) gathered" if docs else None
    if node == "critic":
        reason = output.get("critic_reason")
        return reason or ("approved" if output.get("approved") else None)
    if node == "condense":
        return output.get("question")
    return None


async def _event_stream(request: AskRequest) -> AsyncIterator[str]:
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()
    SENTINEL = object()

    def produce() -> None:
        """Run the blocking generator in a thread, pushing events onto the queue."""
        try:
            for node, output in ask_stream(
                request.question,
                session_id=request.session_id,
                with_critic=request.with_critic,
                use_memory=request.use_memory,
            ):
                loop.call_soon_threadsafe(queue.put_nowait, (node, output))
        except ConfigError as exc:
            loop.call_soon_threadsafe(queue.put_nowait, ("__error__", {"message": str(exc)}))
        except Exception as exc:
            log.exception("stream failed")
            loop.call_soon_threadsafe(
                queue.put_nowait, ("__error__", {"message": f"{type(exc).__name__}: {exc}"})
            )
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, SENTINEL)

    task = asyncio.create_task(asyncio.to_thread(produce))

    try:
        while True:
            item = await queue.get()
            if item is SENTINEL:
                break

            node, output = item

            if node == "__error__":
                yield _sse({"type": "error", "message": output["message"]})
                continue

            if node == "done":
                yield _sse({"type": "answer", **output})
                continue

            steps = (output or {}).get("steps") or []
            yield _sse(
                {
                    "type": "step",
                    "node": node,
                    "title": NODE_LABELS.get(node, node),
                    "label": steps[-1] if steps else node,
                    "detail": _detail_for(node, output or {}),
                }
            )

        yield _sse({"type": "done"})
    finally:
        task.cancel()


@app.post("/api/ask/stream")
async def ask_stream_endpoint(request: AskRequest) -> StreamingResponse:
    return StreamingResponse(
        _event_stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # stops nginx/proxies buffering the stream
        },
    )


# --------------------------------------------------------------------------- #
# Session                                                                      #
# --------------------------------------------------------------------------- #
@app.post("/api/session/clear")
async def clear(request: SessionRequest) -> dict:
    try:
        deleted = await asyncio.to_thread(clear_session, request.session_id)
        return {"session_id": request.session_id, "turns_deleted": deleted}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.api:app", host="0.0.0.0", port=8000, reload=True)
