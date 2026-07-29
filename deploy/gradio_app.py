"""F14 - Gradio UI for the zero-infrastructure deployment path.

This is the "no credit card, no server" option: run it in Google Colab and
`launch(share=True)` returns a public URL valid for ~72 hours. Colab gives ~12 GB
of RAM, so the embedded Qdrant store and local ingestion fit comfortably - unlike
Render's 512 MB free tier.

Run locally:
    pip install gradio
    python deploy/gradio_app.py

Run in Colab: see `deploy/Multi_Agent_Analyst_Colab.ipynb`.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND))

import inspect  # noqa: E402

import gradio as gr  # noqa: E402

from app.config import ConfigError, get_settings  # noqa: E402
from app.pipeline import ask_stream  # noqa: E402

# ---------------------------------------------------------------------------
# Gradio 5 / 6 compatibility
#
# Gradio 6 removed `Chatbot(type=...)` — the OpenAI-style messages format that
# `respond()` yields is now the only format — and moved `theme` from the
# `Blocks` constructor to `launch()`. The Colab notebook installs whatever
# `pip install gradio` resolves to, so pinning a version in code would rot;
# instead each call is filtered against the signature actually present.
# ---------------------------------------------------------------------------
GRADIO_MAJOR = int(gr.__version__.split(".")[0])


def _supported(fn, **kwargs) -> dict:
    """Drop kwargs the installed Gradio does not accept."""
    try:
        allowed = set(inspect.signature(fn).parameters)
    except (TypeError, ValueError):  # pragma: no cover - C-implemented callables
        return kwargs
    return {k: v for k, v in kwargs.items() if k in allowed}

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

EXAMPLES = [
    "How many customers churned in Q3 2025, and why did they leave?",
    "What is our first-response target for a P1 support ticket?",
    "Which industry lost the most customers in 2025?",
    "What percentage of all our customers churned in Q3 2025?",
]


def _trace_markdown(lines: list[str], running: bool) -> str:
    header = "### Agent trace" + ("  ⏳" if running else "  ✅")
    return header + "\n\n" + "\n".join(lines)


def respond(question: str, history: list, session_id: str):
    """Stream the live trace, then the answer. Wired to Gradio's generator API."""
    question = (question or "").strip()
    if not question:
        yield history, "", session_id
        return

    history = history + [{"role": "user", "content": question}]
    trace_lines: list[str] = []
    yield history, _trace_markdown(["_starting the agent team…_"], True), session_id

    final_answer = ""
    try:
        for node, output in ask_stream(question, session_id=session_id or "gradio"):
            if node == "done":
                final_answer = output.get("answer", "")
                approved = output.get("approved", False)
                revisions = output.get("revisions", 0)

                badge = "✅ verified by critic" if approved else "⚠️ unverified"
                if revisions:
                    badge += f" · {revisions} revision(s)"

                sources = output.get("sources") or []
                source_md = ""
                if sources:
                    source_md = "\n\n**Sources**\n" + "\n".join(
                        f"- `{s['kind']}` {s['title']}"
                        + (f" — {s['ref']}" if s["ref"] and s["kind"] != "code" else "")
                        for s in sources
                    )

                history = history + [
                    {"role": "assistant", "content": f"{badge}\n\n{final_answer}{source_md}"}
                ]
                yield history, _trace_markdown(trace_lines, False), session_id
                continue

            steps = (output or {}).get("steps") or []
            label = steps[-1] if steps else node
            trace_lines.append(f"- **{NODE_LABELS.get(node, node)}** — `{label}`")
            yield history, _trace_markdown(trace_lines, True), session_id

    except ConfigError as exc:
        history = history + [{"role": "assistant", "content": f"**Configuration error**\n\n{exc}"}]
        yield history, _trace_markdown(trace_lines, False), session_id
    except Exception as exc:  # noqa: BLE001
        history = history + [
            {"role": "assistant", "content": f"**Error**: {type(exc).__name__}: {exc}"}
        ]
        yield history, _trace_markdown(trace_lines, False), session_id


def build_ui() -> gr.Blocks:
    settings = get_settings()

    blocks_kwargs = _supported(
        gr.Blocks.__init__, title="Multi-Agent AI Analyst", theme=gr.themes.Soft()
    )

    with gr.Blocks(**blocks_kwargs) as demo:
        gr.Markdown(
            "# Multi-Agent AI Analyst\n"
            "A supervisor delegates to specialists — **documents**, **web**, "
            "**SQL**, **code** — and a **critic** verifies the answer before you "
            "see it.\n\n"
            f"Model: `{settings.chat_model}` · "
            f"Web search: {'on' if settings.has_tavily else 'off'} · "
            f"Tracing: {'on' if settings.has_langfuse else 'off'}"
        )

        session = gr.State("gradio-session")

        with gr.Row():
            with gr.Column(scale=3):
                # `type="messages"` is required on Gradio 5 to accept the
                # {"role", "content"} dicts `respond()` yields, and removed on
                # Gradio 6 where that format is the only one.
                chat = gr.Chatbot(
                    **_supported(
                        gr.Chatbot.__init__,
                        height=460,
                        type="messages",
                        label="Conversation",
                    )
                )
                question = gr.Textbox(
                    placeholder="Ask a question…  (try a follow-up: 'and how many in Q4 of that same year?')",
                    label="Question",
                    lines=2,
                )
                with gr.Row():
                    send = gr.Button("Ask", variant="primary")
                    clear = gr.Button("Reset session")
                gr.Examples(examples=EXAMPLES, inputs=question)

            with gr.Column(scale=2):
                trace = gr.Markdown("### Agent trace\n\n_ask a question to see the agents work_")

        send.click(respond, [question, chat, session], [chat, trace, session]).then(
            lambda: "", None, question
        )
        question.submit(respond, [question, chat, session], [chat, trace, session]).then(
            lambda: "", None, question
        )
        clear.click(
            lambda: ([], "### Agent trace\n\n_session cleared_"),
            None,
            [chat, trace],
        )

    return demo


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--share",
        action="store_true",
        help="create a public gradio.live URL (~72h) - the Colab deployment path",
    )
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()

    get_settings().require_llm()

    demo = build_ui()
    # Gradio 6 takes `theme` here rather than on Blocks; `_supported` keeps the
    # same call working on 5.x, where it is ignored.
    demo.launch(
        **_supported(
            gr.Blocks.launch,
            share=args.share,
            server_port=args.port,
            theme=gr.themes.Soft(),
        )
    )
