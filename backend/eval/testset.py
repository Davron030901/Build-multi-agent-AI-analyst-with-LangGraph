"""F11 - the fixed evaluation test set.

12 questions spanning every routing path the rubric asks for:

    doc-only   x3   answerable from the ingested documents alone
    sql-only   x4   requires the database
    code       x2   requires exact computation
    web        x1   cannot be answered from internal sources
    multi-hop  x2   needs two or more specialists in one question

Numeric reference answers are **computed from the seeded database** at import
time (see `eval/ground_truth.py`) rather than hardcoded, so the references stay
correct if the seed is ever regenerated.

`must_contain` gives a cheap, deterministic exact-match signal that does not
depend on a judge model - useful because an LLM judge can be wrong, and for a
"how many" question there is exactly one right number.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.ground_truth import facts

Category = Literal["doc", "sql", "code", "web", "multi-hop"]


@dataclass(frozen=True)
class TestCase:
    """One evaluation question."""

    id: str
    question: str
    category: Category
    reference: str
    # Substrings that MUST appear in a correct answer (usually the number).
    must_contain: list[str] = field(default_factory=list)
    # Agents we expect the supervisor to route to. Used for routing accuracy.
    expects_agents: list[str] = field(default_factory=list)


def build_testset() -> list[TestCase]:
    """Assemble the test set against live ground truth."""
    f = facts()

    return [
        # ---------------- doc-only ----------------
        TestCase(
            id="doc-01",
            question="What caused the forecast accuracy problem in 2025, and how long did it last?",
            category="doc",
            reference=(
                "A change to the demand model's seasonality handling shipped on 2025-06-18 "
                "degraded forecast accuracy for accounts with strong weekly seasonality, "
                "predominantly Retail. Mean absolute percentage error rose from about 11% to "
                "about 19%. It lasted five weeks and was reverted on 2025-07-24."
            ),
            must_contain=["19", "11"],
            expects_agents=["retriever"],
        ),
        TestCase(
            id="doc-02",
            question="What is our first-response target for a P1 support ticket, and when does a P1 escalate?",
            category="doc",
            reference=(
                "The first-response target for a P1 is 1 hour, with an 8-hour resolution target. "
                "Any P1 open longer than 4 hours automatically escalates to the on-call "
                "engineering lead. Three or more P1s from one account in a rolling 30-day window "
                "triggers a mandatory executive review."
            ),
            must_contain=["1 hour", "4 hour"],
            expects_agents=["retriever"],
        ),
        TestCase(
            id="doc-03",
            question="Why did the April 2025 price increase hit Wholesale customers so much harder than the headline percentage suggests?",
            category="doc",
            reference=(
                "Discounts expire automatically at renewal. Wholesale accounts on a 20% discount "
                "that lapsed in the same quarter as the list-price increase experienced an "
                "effective rise of roughly 25-40% (about 39% in the worst case), not the 11-17% "
                "headline increase. Wholesale is also the most price-sensitive, thinnest-margin "
                "segment. They have since been grandfathered at 2024 pricing through 2026."
            ),
            must_contain=["discount"],
            expects_agents=["retriever"],
        ),
        # ---------------- sql-only ----------------
        TestCase(
            id="sql-01",
            question="How many customers churned in Q3 2025?",
            category="sql",
            reference=f"{f['churn_q3_2025']} customers churned in Q3 2025.",
            must_contain=[str(f["churn_q3_2025"])],
            expects_agents=["data"],
        ),
        TestCase(
            id="sql-02",
            question="How many active customers do we have, and what is their total MRR?",
            category="sql",
            reference=(
                f"There are {f['active_customers']} active customers "
                f"with a combined MRR of ${f['active_mrr']:,.2f}."
            ),
            must_contain=[str(f["active_customers"])],
            expects_agents=["data"],
        ),
        TestCase(
            id="sql-03",
            question="Which industry lost the most customers in 2025?",
            category="sql",
            reference=f"{f['most_churned_industry_2025']} lost the most customers in 2025.",
            must_contain=[str(f["most_churned_industry_2025"])],
            expects_agents=["data"],
        ),
        TestCase(
            id="sql-04",
            question="How many forecast_accuracy support tickets were opened between 18 June and 24 July 2025?",
            category="sql",
            reference=(
                f"{f['forecast_accuracy_tickets_regression_window']} forecast_accuracy tickets "
                f"were opened in the regression window (2025-06-18 to 2025-07-24)."
            ),
            must_contain=[str(f["forecast_accuracy_tickets_regression_window"])],
            expects_agents=["data"],
        ),
        # ---------------- code ----------------
        TestCase(
            id="code-01",
            question=(
                "If monthly recurring revenue grows from 98,000 to 141,000 over 24 months, "
                "what is the compound monthly growth rate as a percentage, to two decimal places?"
            ),
            category="code",
            reference="(141000/98000)^(1/24) - 1 = 1.53% compound monthly growth.",
            must_contain=["1.5"],
            expects_agents=["code"],
        ),
        TestCase(
            id="code-02",
            question=(
                "Our quarterly churn counts for 2025 were 3, 4, 14 and 7. "
                "What is the mean and the population standard deviation?"
            ),
            category="code",
            reference="The mean is 7.0 and the population standard deviation is about 4.30.",
            must_contain=["7"],
            expects_agents=["code"],
        ),
        # ---------------- web ----------------
        TestCase(
            id="web-01",
            question="What does the RAGAS library measure with its 'faithfulness' metric?",
            category="web",
            reference=(
                "RAGAS faithfulness measures how factually consistent a generated answer is with "
                "the retrieved context: the proportion of claims in the answer that can be "
                "inferred from the provided context. It detects hallucination, and is scored 0-1."
            ),
            must_contain=["context"],
            expects_agents=["web"],
        ),
        # ---------------- multi-hop ----------------
        TestCase(
            id="multi-01",
            question="How many customers churned in Q3 2025, and what was the main reason they left?",
            category="multi-hop",
            reference=(
                f"{f['churn_q3_2025']} customers churned in Q3 2025. The largest single reason was "
                f"{f['top_churn_reason_q3_2025']} ({f['top_churn_reason_q3_2025_count']} accounts), "
                f"caused by the June 2025 seasonality regression that raised forecast error from "
                f"about 11% to about 19%, hitting Retail accounts hardest."
            ),
            must_contain=[str(f["churn_q3_2025"]), "forecast"],
            expects_agents=["data", "retriever"],
        ),
        TestCase(
            id="multi-02",
            question=(
                "What percentage of all our customers churned in Q3 2025, "
                "and was that worse than the whole of 2024?"
            ),
            category="multi-hop",
            reference=(
                f"{f['churn_q3_2025']} of {f['total_customers']} customers churned in Q3 2025, "
                f"which is {100 * f['churn_q3_2025'] / f['total_customers']:.1f}%. "
                f"That single quarter exceeded the {f['churn_2024_total']} customers lost in the "
                f"whole of 2024, making it the worst retention quarter in company history."
            ),
            # The question asks for a percentage, so check the percentage. An
            # earlier version checked the raw counts and passed by coincidence:
            # "7.142857..." contains "14".
            must_contain=[f"{100 * f['churn_q3_2025'] / f['total_customers']:.1f}"],
            expects_agents=["data"],
        ),
    ]


TESTSET_SIZE = 12


def summary() -> str:
    cases = build_testset()
    by_category: dict[str, int] = {}
    for case in cases:
        by_category[case.category] = by_category.get(case.category, 0) + 1
    parts = ", ".join(f"{k}={v}" for k, v in sorted(by_category.items()))
    return f"{len(cases)} questions ({parts})"


if __name__ == "__main__":
    print(summary())
    for case in build_testset():
        print(f"\n[{case.id}] ({case.category})  {case.question}")
        print(f"    reference   : {case.reference}")
        print(f"    must contain: {case.must_contain}")
