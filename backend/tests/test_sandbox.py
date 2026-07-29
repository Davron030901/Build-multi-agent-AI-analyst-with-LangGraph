"""F6 - sandbox. Offline: proves the runtime cap and the isolation actually hold."""

from __future__ import annotations

import pytest

from app.sandbox import SandboxError, preflight, run_python, strip_code


def test_runs_correct_arithmetic():
    result = run_python("print(2 ** 10)")
    assert result.ok
    assert result.stdout.strip() == "1024"


def test_stdlib_is_available():
    code = "import math, statistics\nprint(round(math.sqrt(144)), statistics.mean([2, 4, 6]))"
    result = run_python(code)
    assert result.ok
    assert result.stdout.strip() == "12 4"


def test_timeout_kills_an_infinite_loop():
    """The runtime cap the rubric requires - an endless loop must not hang the app."""
    result = run_python("while True:\n    pass", timeout_s=3)
    assert result.timed_out
    assert not result.ok
    assert "TIMEOUT" in result.summary()
    assert result.duration_s <= 6  # killed near the cap, not left running


def test_runtime_error_is_reported_not_raised():
    result = run_python("print(1 / 0)")
    assert not result.ok
    assert not result.timed_out
    assert "ZeroDivisionError" in result.summary()


def test_credentials_are_not_visible_to_generated_code():
    """The child env is scrubbed, so injected code cannot exfiltrate API keys."""
    code = (
        "import os\n"
        "print('OPENAI_API_KEY' in os.environ, 'TAVILY_API_KEY' in os.environ)"
    )
    # os.environ is denylisted, so bypass pre-flight to test the env itself.
    result = run_python(code, skip_preflight=True)
    assert result.ok
    assert result.stdout.strip() == "False False"


def test_site_packages_are_unavailable_by_default():
    result = run_python("import pandas")
    assert not result.ok
    assert "ModuleNotFoundError" in result.summary()


def test_output_is_truncated():
    result = run_python("print('x' * 10000)", max_output_chars=500)
    assert result.ok
    assert len(result.stdout) < 700
    assert "truncated" in result.stdout


@pytest.mark.parametrize(
    "code",
    [
        "import subprocess; subprocess.run(['ls'])",
        "import socket; socket.socket()",
        "import os; os.system('echo hi')",
        "open('/tmp/evil.txt', 'w').write('x')",
        "import requests; requests.get('http://example.com')",
        "__import__('os').system('echo hi')",
        "import os; print(os.environ)",
    ],
)
def test_preflight_rejects_dangerous_code(code):
    with pytest.raises(SandboxError):
        preflight(code)


def test_preflight_allows_pure_computation():
    preflight("import math\nprint(math.factorial(10))")  # must not raise


def test_strips_markdown_fences():
    assert strip_code("```python\nprint(1)\n```") == "print(1)"


def test_empty_code_is_refused():
    with pytest.raises(SandboxError):
        run_python("   ")
