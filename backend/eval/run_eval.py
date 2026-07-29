"""F11 - the evaluation harness.

Runs the fixed test set through the graph twice - once WITH the critic and once
WITHOUT - and reports both tables, so the critic's contribution is measurable
rather than asserted.

Metrics
-------
* **RAGAS**        faithfulness, answer_relevancy, context_precision,
                   context_recall. Grounding of the answer in the evidence the
                   system actually retrieved.
* **LLM-judge**    1-5 against a reference answer. Catches confidently-wrong
                   answers that are perfectly grounded in the wrong context.
* **Exact match**  deterministic substring check on the key number. No model in
                   the loop, so it cannot be gamed by a persuasive answer.
* **Routing**      did the supervisor call the specialists the question needs?

Usage
-----
    python -m eval.run_eval                    # both configurations, full set
    python -m eval.run_eval --no-ragas         # judge + exact match only (fast)
    python -m eval.run_eval --critic-only      # skip the without-critic run
    python -m eval.run_eval --limit 3          # smoke test on 3 questions

RAGAS is an optional dependency (`pip install -r requirements-eval.txt`); the
harness reports "not installed" and continues without it.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from app.pipeline import ask
from app.tracing import flush
from eval.judge import exact_match, judge_answer
from eval.testset import TestCase, build_testset, summary

RESULTS_DIR = Path(__file__).resolve().parent / "results"


# --------------------------------------------------------------------------- #
# Per-question record                                                          #
# --------------------------------------------------------------------------- #
@dataclass
class CaseResult:
    id: str
    category: str
    question: str
    answer: str
    reference: str
    steps: list[str]
    contexts: list[str] = field(default_factory=list)
    judge_score: int = 0
    judge_reason: str = ""
    exact: Optional[bool] = None
    routed_correctly: Optional[bool] = None
    approved: bool = False
    revisions: int = 0
    latency_s: float = 0.0


def _routed_correctly(case: TestCase, steps: list[str]) -> Optional[bool]:
    """Did every expected specialist actually run?"""
    if not case.expects_agents:
        return None
    blob = " ".join(steps)
    return all(f"{agent}(" in blob or f" {agent}" in blob for agent in case.expects_agents)


def run_configuration(
    cases: list[TestCase],
    with_critic: bool,
    session_prefix: str,
    verbose: bool = True,
) -> list[CaseResult]:
    """Run the whole test set under one configuration."""
    label = "with critic" if with_critic else "without critic"
    if verbose:
        print(f"\n{'=' * 78}\nRunning {len(cases)} questions - {label}\n{'=' * 78}")

    results: list[CaseResult] = []
    for i, case in enumerate(cases, start=1):
        started = time.monotonic()
        # A fresh session per case: the test set is independent questions, and
        # leaking memory between them would contaminate the measurement.
        answer = ask(
            case.question,
            session_id=f"{session_prefix}-{case.id}",
            with_critic=with_critic,
            use_memory=False,
        )
        latency = time.monotonic() - started

        judged = judge_answer(case.question, answer.answer, case.reference)
        result = CaseResult(
            id=case.id,
            category=case.category,
            question=case.question,
            answer=answer.answer,
            reference=case.reference,
            steps=answer.steps,
            contexts=answer.contexts(),
            judge_score=judged.score,
            judge_reason=judged.reason,
            exact=exact_match(answer.answer, case.must_contain),
            routed_correctly=_routed_correctly(case, answer.steps),
            approved=answer.approved,
            revisions=answer.revisions,
            latency_s=round(latency, 2),
        )
        results.append(result)

        if verbose:
            mark = {True: "PASS", False: "FAIL", None: " -- "}[result.exact]
            print(
                f"  [{i:>2}/{len(cases)}] {case.id:<10} {case.category:<10} "
                f"judge={judged.score}/5  exact={mark}  {latency:>5.1f}s"
            )
            if result.exact is False:
                print(f"           expected {case.must_contain} | got: {answer.answer[:110]!r}")

    return results


# --------------------------------------------------------------------------- #
# RAGAS                                                                        #
# --------------------------------------------------------------------------- #
def run_ragas(results: list[CaseResult]) -> Optional[dict]:
    """Score the run with RAGAS. Returns None when ragas is unavailable."""
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import (
            answer_relevancy,
            context_precision,
            context_recall,
            faithfulness,
        )
    except ImportError:
        return None

    usable = [r for r in results if r.contexts and r.answer]
    if not usable:
        return None

    settings = get_settings()
    dataset = Dataset.from_dict(
        {
            "question": [r.question for r in usable],
            "answer": [r.answer for r in usable],
            "contexts": [r.contexts for r in usable],
            "ground_truth": [r.reference for r in usable],
        }
    )

    try:
        # RAGAS needs its own LLM + embeddings; reuse the configured provider so
        # the harness works on whichever provider the user set in .env.
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from ragas.llms import LangchainLLMWrapper

        from app.llm import get_embeddings, get_llm

        scores = evaluate(
            dataset,
            metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
            llm=LangchainLLMWrapper(get_llm(temperature=0, settings=settings)),
            embeddings=LangchainEmbeddingsWrapper(get_embeddings(settings)),
            raise_exceptions=False,
        )
        frame = scores.to_pandas()
        return {
            metric: round(float(frame[metric].mean(skipna=True)), 4)
            for metric in ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
            if metric in frame.columns
        }
    except Exception as exc:  # noqa: BLE001 - RAGAS is brittle; never kill the run
        print(f"  RAGAS failed: {type(exc).__name__}: {exc}")
        return None


# --------------------------------------------------------------------------- #
# Reporting                                                                    #
# --------------------------------------------------------------------------- #
def aggregate(results: list[CaseResult], ragas: Optional[dict]) -> dict:
    judged = [r.judge_score for r in results if r.judge_score > 0]
    exacts = [r.exact for r in results if r.exact is not None]
    routed = [r.routed_correctly for r in results if r.routed_correctly is not None]

    out = {
        "n": len(results),
        "judge_mean": round(sum(judged) / len(judged), 2) if judged else 0.0,
        "judge_pass_rate": round(sum(1 for s in judged if s >= 4) / len(judged), 3) if judged else 0.0,
        "exact_match_rate": round(sum(1 for e in exacts if e) / len(exacts), 3) if exacts else 0.0,
        "routing_accuracy": round(sum(1 for r in routed if r) / len(routed), 3) if routed else 0.0,
        "mean_latency_s": round(sum(r.latency_s for r in results) / len(results), 2) if results else 0.0,
        "mean_revisions": round(sum(r.revisions for r in results) / len(results), 2) if results else 0.0,
    }
    if ragas:
        out.update(ragas)
    return out


def _table(rows: list[tuple[str, str, str]], headers: tuple[str, str, str]) -> str:
    widths = [
        max(len(headers[i]), max((len(r[i]) for r in rows), default=0)) for i in range(3)
    ]
    line = "| " + " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)) + " |"
    sep = "|" + "|".join("-" * (w + 2) for w in widths) + "|"
    body = [
        "| " + " | ".join(r[i].ljust(widths[i]) for i in range(3)) + " |" for r in rows
    ]
    return "\n".join([line, sep, *body])


METRIC_LABELS = [
    ("judge_mean", "LLM-judge mean (1-5)"),
    ("judge_pass_rate", "LLM-judge pass rate (>=4)"),
    ("exact_match_rate", "Exact match on key figure"),
    ("routing_accuracy", "Routing accuracy"),
    ("faithfulness", "RAGAS faithfulness"),
    ("answer_relevancy", "RAGAS answer relevancy"),
    ("context_precision", "RAGAS context precision"),
    ("context_recall", "RAGAS context recall"),
    ("mean_revisions", "Mean revisions"),
    ("mean_latency_s", "Mean latency (s)"),
]


def comparison_table(with_critic: dict, without_critic: Optional[dict]) -> str:
    rows: list[tuple[str, str, str]] = []
    for key, label in METRIC_LABELS:
        if key not in with_critic and (not without_critic or key not in without_critic):
            continue
        a = with_critic.get(key)
        b = without_critic.get(key) if without_critic else None
        rows.append(
            (
                label,
                "n/a" if a is None else f"{a}",
                "n/a" if b is None else f"{b}",
            )
        )
    return _table(rows, ("Metric", "With critic", "Without critic"))


def per_category_table(results: list[CaseResult]) -> str:
    buckets: dict[str, list[CaseResult]] = {}
    for r in results:
        buckets.setdefault(r.category, []).append(r)

    rows: list[tuple[str, str, str]] = []
    for category in sorted(buckets):
        group = buckets[category]
        scores = [r.judge_score for r in group if r.judge_score > 0]
        exacts = [r.exact for r in group if r.exact is not None]
        rows.append(
            (
                category,
                f"{sum(scores) / len(scores):.2f}" if scores else "n/a",
                f"{sum(1 for e in exacts if e)}/{len(exacts)}" if exacts else "n/a",
            )
        )
    return _table(rows, ("Category", "Judge mean", "Exact match"))


def write_report(
    with_results: list[CaseResult],
    with_agg: dict,
    without_results: Optional[list[CaseResult]],
    without_agg: Optional[dict],
) -> tuple[Path, Path]:
    """Persist JSON (machine) and Markdown (README-ready)."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    payload = {
        "testset": summary(),
        "provider": get_settings().provider,
        "chat_model": get_settings().chat_model,
        "with_critic": {"aggregate": with_agg, "cases": [asdict(r) for r in with_results]},
    }
    if without_results is not None:
        payload["without_critic"] = {
            "aggregate": without_agg,
            "cases": [asdict(r) for r in without_results],
        }

    json_path = RESULTS_DIR / "eval_results.json"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    settings = get_settings()
    md = [
        "# Evaluation results",
        "",
        f"- Test set: {summary()}",
        f"- Provider: `{settings.provider}` / `{settings.chat_model}`",
        "",
        "## With critic vs without critic",
        "",
        comparison_table(with_agg, without_agg),
        "",
        "## Per category (with critic)",
        "",
        per_category_table(with_results),
        "",
        "## Per question (with critic)",
        "",
    ]
    rows = [
        (
            r.id,
            f"{r.judge_score}/5",
            {True: "pass", False: "FAIL", None: "-"}[r.exact],
        )
        for r in with_results
    ]
    md.append(_table(rows, ("Question", "Judge", "Exact")))
    md.append("")

    md_path = RESULTS_DIR / "eval_results.md"
    md_path.write_text("\n".join(md), encoding="utf-8")
    return json_path, md_path


# --------------------------------------------------------------------------- #
# Entry point                                                                  #
# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluation harness (F11)")
    parser.add_argument("--limit", type=int, default=0, help="run only the first N questions")
    parser.add_argument("--no-ragas", action="store_true", help="skip RAGAS metrics")
    parser.add_argument("--critic-only", action="store_true", help="skip the without-critic run")
    parser.add_argument("--category", type=str, default=None, help="filter to one category")
    args = parser.parse_args()

    settings = get_settings()
    settings.require_llm()

    cases = build_testset()
    if args.category:
        cases = [c for c in cases if c.category == args.category]
    if args.limit:
        cases = cases[: args.limit]

    print("Multi-Agent AI Analyst - evaluation harness (F11)")
    print(f"  test set : {len(cases)} questions")
    print(f"  provider : {settings.provider} / {settings.chat_model}")
    print(f"  langfuse : {'on' if settings.has_langfuse else 'off'}")

    with_results = run_configuration(cases, with_critic=True, session_prefix="eval-critic")
    with_ragas = None if args.no_ragas else run_ragas(with_results)
    if with_ragas is None and not args.no_ragas:
        print("\n  RAGAS not available (pip install -r requirements-eval.txt) - "
              "reporting judge + exact match only.")
    with_agg = aggregate(with_results, with_ragas)

    without_results = without_agg = None
    if not args.critic_only:
        without_results = run_configuration(cases, with_critic=False, session_prefix="eval-nocritic")
        without_ragas = None if args.no_ragas else run_ragas(without_results)
        without_agg = aggregate(without_results, without_ragas)

    print(f"\n{'=' * 78}\nRESULTS\n{'=' * 78}\n")
    print(comparison_table(with_agg, without_agg))
    print("\nPer category (with critic):\n")
    print(per_category_table(with_results))

    json_path, md_path = write_report(with_results, with_agg, without_results, without_agg)
    print(f"\nWritten:\n  {json_path}\n  {md_path}")

    flush(settings)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
