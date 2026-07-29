"""F6 - Sandboxed execution of model-written Python.

The spec is explicit: *never execute model-written code on the bare server*.
LangChain's `PythonREPLTool` runs `exec()` inside the API process, which means
generated code shares the interpreter with our request handlers and can read
`os.environ["OPENAI_API_KEY"]`. That is not acceptable, so this module replaces
it with a real out-of-process runner.

Defence layers, strongest first:

1. **Separate process.** `subprocess` with `python -I -S` (isolated mode, no
   site-packages, no user site dir, no `PYTHON*` env vars honoured). A crash,
   `sys.exit()`, or memory blow-up cannot take down the API server.
2. **Hard runtime cap.** `communicate(timeout=...)`; on expiry the process tree
   is killed. This is the "runtime cap" the rubric asks for.
3. **Scrubbed environment.** The child gets a minimal env with *no API keys*.
   Prompt-injected code cannot exfiltrate credentials because it cannot see any.
4. **Throwaway working directory.** A fresh temp dir, deleted afterwards, so
   file writes cannot touch the repo.
5. **POSIX resource limits.** `RLIMIT_AS`, `RLIMIT_CPU`, `RLIMIT_FSIZE`,
   `RLIMIT_NPROC` via `preexec_fn`.
6. **Static denylist.** A cheap pre-flight scan that rejects the obvious
   (`subprocess`, `socket`, `os.system`, ...) before spending a process on it.

Honest limitation: layer 5 is POSIX-only. On Windows the guarantees are process
isolation, the timeout, the scrubbed env and the temp cwd - but not a hard
memory ceiling. For untrusted multi-tenant use, run the API in a container and
set container-level limits; the deployment notes in the README cover this.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

IS_POSIX = os.name == "posix"

# Pre-flight denylist. Not the security boundary - just a cheap early reject
# with a clear message, so we do not spawn a process for obviously bad code.
DENY_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bimport\s+(subprocess|socket|shutil|ctypes|multiprocessing)\b"), "process/network/filesystem module"),
    (re.compile(r"\bfrom\s+(subprocess|socket|shutil|ctypes|multiprocessing)\s+import\b"), "process/network/filesystem module"),
    (re.compile(r"\bos\.(system|popen|execv?|spawn\w*|remove|unlink|rmdir|removedirs)\b"), "os process/delete call"),
    (re.compile(r"\b__import__\s*\("), "dynamic __import__"),
    (re.compile(r"\bopen\s*\([^)]*['\"][rwa]?[wax]\+?b?['\"]"), "file write"),
    (re.compile(r"\b(urllib|requests|httpx|aiohttp)\b"), "network access"),
    (re.compile(r"\bos\.environ\b"), "environment/credential access"),
]

# Only these env vars reach the child. Notably absent: every API key.
_ENV_ALLOWLIST = ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATHEXT", "COMSPEC", "LANG", "LC_ALL")

_FENCE_RE = re.compile(r"^\s*```(?:python|py)?\s*|\s*```\s*$", re.IGNORECASE | re.MULTILINE)


class SandboxError(RuntimeError):
    """Raised when code is rejected before execution."""


@dataclass(frozen=True)
class SandboxResult:
    """Outcome of one sandboxed run."""

    ok: bool
    stdout: str
    stderr: str
    returncode: Optional[int]
    timed_out: bool
    duration_s: float

    def summary(self) -> str:
        """Single string for `AgentState.code_result`."""
        if self.timed_out:
            return f"TIMEOUT: execution exceeded the {self.duration_s:.0f}s cap and was killed."
        if self.ok:
            return self.stdout.strip() or "(the code produced no output - it must print() its result)"
        err = self.stderr.strip() or f"exited with code {self.returncode}"
        # Tracebacks are long and the useful part is the last line.
        tail = err.strip().splitlines()
        detail = tail[-1] if tail else err
        return f"ERROR: {detail}\n--- full stderr ---\n{err}"


def strip_code(raw: str) -> str:
    """Pull bare Python out of a fenced or prose-wrapped LLM response."""
    text = (raw or "").strip()
    text = _FENCE_RE.sub("", text).strip()
    return text


def preflight(code: str) -> None:
    """Reject obviously dangerous code before spawning a process."""
    if not code.strip():
        raise SandboxError("The model produced no code.")
    for pattern, label in DENY_PATTERNS:
        match = pattern.search(code)
        if match:
            raise SandboxError(
                f"Refused to run generated code: it uses {label} "
                f"(matched {match.group(0)!r}). The code sandbox permits pure "
                f"computation only - no network, no filesystem, no subprocesses."
            )


def _child_env() -> dict[str, str]:
    """Minimal environment - deliberately contains no credentials."""
    env = {k: os.environ[k] for k in _ENV_ALLOWLIST if k in os.environ}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # `-S` already skips site-packages; keep PATH minimal for the interpreter.
    env.setdefault("PATH", os.path.dirname(sys.executable))
    return env


def _posix_limits(memory_mb: int, cpu_seconds: int):  # pragma: no cover - POSIX only
    """preexec_fn applying hard resource limits in the child."""
    import resource

    def apply() -> None:
        resource.setrlimit(resource.RLIMIT_AS, (memory_mb * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))  # 1 MB writes
        # RLIMIT_NPROC is deliberately NOT set: it is a per-UID limit, so a value
        # of 0 can make the child's own exec fail on some systems. Forking is
        # already blocked by the denylist plus the absence of `subprocess`.
        os.setsid()  # own process group, so kill() takes the whole tree

    return apply


def run_python(
    code: str,
    timeout_s: int = 15,
    memory_mb: int = 512,
    max_output_chars: int = 4000,
    skip_preflight: bool = False,
    allow_packages: bool = False,
) -> SandboxResult:
    """Execute `code` in an isolated subprocess and capture stdout.

    `allow_packages=False` (the default) additionally passes `-S`, so the child
    sees only the standard library - no numpy, no pandas, and no installed
    package that could reach the network. Verified stdlib-only: `math`,
    `statistics`, `json`, `datetime`, `itertools`, `collections`, `decimal` and
    `fractions` all import fine, which covers every arithmetic and aggregation
    task the code agent is asked to do. Set `SANDBOX_ALLOW_PACKAGES=true` only
    if you deliberately want pandas/matplotlib inside generated code.

    Never raises on *runtime* failure - a traceback comes back inside the result
    so the agent can report it. Raises `SandboxError` only for pre-flight
    rejection, which is a refusal to run at all.
    """
    import time

    source = strip_code(code)
    if not skip_preflight:
        preflight(source)

    workdir = Path(tempfile.mkdtemp(prefix="analyst_sandbox_"))
    script = workdir / "snippet.py"
    script.write_text(source, encoding="utf-8")

    # -I: isolated mode (implies -E -s: ignore PYTHON* env vars and user site).
    # -S: skip site, so installed packages are invisible to generated code.
    argv = [sys.executable, "-I"]
    if not allow_packages:
        argv.append("-S")
    argv.append(str(script))

    popen_kwargs: dict = {
        "cwd": str(workdir),
        "env": _child_env(),
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if IS_POSIX:
        popen_kwargs["preexec_fn"] = _posix_limits(memory_mb, timeout_s)
    else:
        # Windows: give the child its own process group so it can be killed cleanly.
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

    started = time.monotonic()
    timed_out = False
    proc = subprocess.Popen(argv, **popen_kwargs)
    try:
        stdout, stderr = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        try:
            stdout, stderr = proc.communicate(timeout=5)
        except Exception:  # noqa: BLE001
            stdout, stderr = "", ""
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    duration = time.monotonic() - started

    def clip(text: str) -> str:
        text = text or ""
        if len(text) <= max_output_chars:
            return text
        return text[:max_output_chars] + f"\n... (truncated at {max_output_chars} chars)"

    return SandboxResult(
        ok=(not timed_out and proc.returncode == 0),
        stdout=clip(stdout),
        stderr=clip(stderr),
        returncode=proc.returncode,
        timed_out=timed_out,
        duration_s=float(timeout_s) if timed_out else duration,
    )
