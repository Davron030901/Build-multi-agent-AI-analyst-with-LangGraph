"""F6 - Code agent (writes and runs Python for exact computation).

LLMs are unreliable at arithmetic, so anything numeric that is not a database
question goes through real execution. Execution happens in `app.sandbox`: a
separate process, hard timeout, scrubbed environment, throwaway cwd, stdlib
only. Nothing is `exec()`d in the API process.

When the data agent has already produced a SQL result, it is passed into the
prompt so the code agent can compute *over* those numbers (the SQL -> code
multi-hop path the rubric asks for).
"""

from __future__ import annotations

from typing import Optional

from app.config import Settings, get_settings
from app.llm import get_llm
from app.sandbox import SandboxError, run_python, strip_code
from app.state import AgentState, Source, original_question_note, target_question

CODE_PROMPT = """Write a short Python program that computes the answer to the question.

Question: {question}
{context}
Rules:
- Output ONLY Python code. No prose, no markdown fences, no explanation.
- The STANDARD LIBRARY ONLY. `math`, `statistics`, `datetime`, `json`,
  `itertools`, `collections`, `decimal` and `fractions` are available.
  numpy, pandas and matplotlib are NOT available.
- No file access, no network, no subprocesses, no os.environ.
- print() the final answer, with a short label. The printed output IS the result.
- If numbers were supplied above, use them; do not invent different ones.
- Respect any requested units and rounding exactly. "as a percentage" means
  multiply the ratio by 100 and print it with a % sign - 0.0153 is NOT 1.53%.
"""

RETRY_PROMPT = """That program failed.

Program:
{code}

Error:
{error}

Write a corrected program. Standard library only. Output ONLY Python code."""

MAX_ATTEMPTS = 2


def _context_block(state: AgentState) -> str:
    """Everything the code agent needs beyond its own sub-task."""
    parts: list[str] = []
    note = original_question_note(state)
    if note:
        parts.append(note.strip())
    if state.get("sql_result"):
        parts.append(f"Numbers already retrieved from the database:\n{state['sql_result']}")
    return ("\n" + "\n\n".join(parts) + "\n") if parts else ""


def code_agent(state: AgentState, settings: Optional[Settings] = None) -> dict:
    """Generate Python, run it in the sandbox, store stdout in `code_result`."""
    s = settings or get_settings()
    question = target_question(state)  # the delegated sub-task, not the whole question
    llm = get_llm(temperature=0, settings=s)

    messages: list = [
        ("human", CODE_PROMPT.format(question=question, context=_context_block(state)))
    ]
    code = ""
    last_error = ""

    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw = llm.invoke(messages).content
        code = strip_code(raw if isinstance(raw, str) else str(raw))

        try:
            result = run_python(
                code,
                timeout_s=s.code_timeout_s,
                max_output_chars=s.code_max_output_chars,
                allow_packages=s.sandbox_allow_packages,
            )
        except SandboxError as exc:
            # Pre-flight refusal (network, filesystem, subprocess, ...).
            last_error = str(exc)
            if attempt < MAX_ATTEMPTS:
                messages.append(("ai", code))
                messages.append(("human", RETRY_PROMPT.format(code=code, error=last_error)))
                continue
            return {
                "code_result": f"REFUSED: {last_error}",
                "steps": state["steps"] + ["code(refused by sandbox)"],
            }

        if result.ok:
            note = "" if attempt == 1 else f" (succeeded on attempt {attempt})"
            # Append, for the same reason as the data agent: two computations on
            # one question must not clobber each other.
            header = f"# answering: {question}\n" if state.get("subtask") else ""
            block = f"{header}{result.summary()}"
            previous = state.get("code_result")

            return {
                "code_result": f"{previous}\n\n{block}" if previous else block,
                "sources": list(state.get("sources") or []) + [
                    Source(kind="code", title=f"sandboxed python ({result.duration_s:.2f}s)", ref=code)
                ],
                "steps": state["steps"] + [f"code{note}"],
            }

        last_error = result.summary()
        if result.timed_out:
            # Retrying a timeout usually just burns the cap again.
            return {
                "code_result": last_error,
                "steps": state["steps"] + [f"code(timeout {s.code_timeout_s}s)"],
            }

        if attempt < MAX_ATTEMPTS:
            messages.append(("ai", code))
            messages.append(("human", RETRY_PROMPT.format(code=code, error=result.stderr or last_error)))

    return {
        "code_result": last_error or "ERROR: code execution failed.",
        "steps": state["steps"] + ["code(failed)"],
    }
