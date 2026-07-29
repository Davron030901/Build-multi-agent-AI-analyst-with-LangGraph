"""F11 - LLM-as-judge.

Scores each answer 1-5 against a reference answer. Complements RAGAS: RAGAS
measures grounding in the *retrieved context*, which cannot tell you whether the
system retrieved the *wrong* context confidently. The judge compares against a
known-correct reference, so it catches that.

Two deliberate choices:

* **Temperature 0 and an explicit rubric per score.** "Rate 1-5" without a rubric
  produces 4s for everything.
* **The judge is told to ignore wording.** Otherwise it penalises correct answers
  for being phrased differently from the reference, which measures nothing.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel, Field

from app.llm import structured

JUDGE_PROMPT = """You are grading an AI analyst's answer against a reference answer.

Question:
{question}

Reference answer (known correct):
{reference}

Answer to grade:
{answer}

Score 1-5 on FACTUAL AGREEMENT with the reference:

5 - Fully correct. Every fact and number matches the reference. May be phrased
    differently, be shorter, or add correct extra detail.
4 - Correct on the main point, but omits a secondary fact the reference gives,
    or is vaguer than it should be. No wrong statements.
3 - Partially correct. Gets some of it right but misses or muddles a key fact.
    Or answers only part of a multi-part question without saying so.
2 - Mostly wrong. A central number or claim contradicts the reference.
1 - Wrong, irrelevant, or refuses to answer something the reference answers.

Grading rules:
- Judge FACTS, not style, length, tone, or formatting.
- A different phrasing of the same fact scores the same as the reference.
- A number that differs from the reference is a factual error: score 2 or below.
- An answer that correctly says a part is unsupported by the evidence, where the
  reference DOES answer it, scores 3 - honest but incomplete.
- Extra correct detail beyond the reference does not reduce the score."""


class Judgement(BaseModel):
    score: int = Field(description="Integer 1-5 per the rubric.", ge=1, le=5)
    reason: str = Field(description="One sentence naming the specific agreement or discrepancy.")


@dataclass(frozen=True)
class JudgeResult:
    score: int
    reason: str
    ok: bool  # False when the judge itself failed


def judge_answer(question: str, answer: str, reference: str) -> JudgeResult:
    """Score one answer. A judge failure returns score 0 and `ok=False`."""
    if not (answer or "").strip():
        return JudgeResult(score=1, reason="empty answer", ok=True)

    try:
        verdict: Judgement = structured(Judgement, temperature=0.0).invoke(
            JUDGE_PROMPT.format(question=question, reference=reference, answer=answer)
        )
        return JudgeResult(
            score=max(1, min(5, int(verdict.score))),
            reason=(verdict.reason or "").strip(),
            ok=True,
        )
    except Exception as exc:  # noqa: BLE001
        return JudgeResult(score=0, reason=f"judge failed: {type(exc).__name__}", ok=False)


def exact_match(answer: str, must_contain: list[str]) -> Optional[bool]:
    """Deterministic check: do the required substrings appear?

    Returns None when a case declares no requirements, so it can be excluded
    from the average rather than counted as a pass.
    """
    if not must_contain:
        return None
    blob = (answer or "").lower()
    return all(token.lower() in blob for token in must_contain)
