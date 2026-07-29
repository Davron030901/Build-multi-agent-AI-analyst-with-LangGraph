"""Ground-truth values computed live from the seeded database.

The evaluation test set (F11) needs reference answers. Hardcoding them would rot
the moment the seed changes, so every numeric reference is derived by running
the canonical SQL here. If `ingestion/seed_db.py` is regenerated, the references
follow automatically.

Run standalone to print the facts:  python -m eval.ground_truth
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import scalar

# Canonical SQL for each fact the test set asks about.
FACTS: dict[str, str] = {
    "total_customers": "SELECT COUNT(*) FROM customers",
    "active_customers": "SELECT COUNT(*) FROM customers WHERE churn_date IS NULL",
    "churn_q3_2025": (
        "SELECT COUNT(*) FROM customers "
        "WHERE churn_date BETWEEN '2025-07-01' AND '2025-09-30'"
    ),
    "churn_q4_2025": (
        "SELECT COUNT(*) FROM customers "
        "WHERE churn_date BETWEEN '2025-10-01' AND '2025-12-31'"
    ),
    "churn_2024_total": (
        "SELECT COUNT(*) FROM customers "
        "WHERE churn_date BETWEEN '2024-01-01' AND '2024-12-31'"
    ),
    "top_churn_reason_q3_2025": (
        "SELECT churn_reason FROM customers "
        "WHERE churn_date BETWEEN '2025-07-01' AND '2025-09-30' "
        "GROUP BY churn_reason ORDER BY COUNT(*) DESC LIMIT 1"
    ),
    "top_churn_reason_q3_2025_count": (
        "SELECT COUNT(*) FROM customers "
        "WHERE churn_date BETWEEN '2025-07-01' AND '2025-09-30' "
        "AND churn_reason = 'forecast_accuracy'"
    ),
    "enterprise_customers": "SELECT COUNT(*) FROM customers WHERE plan = 'Enterprise'",
    "active_mrr": "SELECT ROUND(SUM(mrr), 2) FROM customers WHERE churn_date IS NULL",
    "avg_p1_resolution_days": (
        "SELECT ROUND(AVG(resolution_days), 2) FROM support_tickets WHERE priority = 'P1'"
    ),
    "forecast_accuracy_tickets_regression_window": (
        "SELECT COUNT(*) FROM support_tickets WHERE category = 'forecast_accuracy' "
        "AND created_date BETWEEN '2025-06-18' AND '2025-07-24'"
    ),
    "avg_days_to_first_forecast_enterprise": (
        "SELECT ROUND(AVG(o.days_to_first_forecast), 1) FROM onboarding o "
        "JOIN customers c ON c.customer_id = o.customer_id "
        "WHERE c.plan = 'Enterprise' AND o.days_to_first_forecast IS NOT NULL"
    ),
    "implementation_revenue_2025": (
        "SELECT ROUND(SUM(amount), 2) FROM orders WHERE order_type = 'implementation' "
        "AND order_date BETWEEN '2025-01-01' AND '2025-12-31'"
    ),
    "most_churned_industry_2025": (
        "SELECT industry FROM customers "
        "WHERE churn_date BETWEEN '2025-01-01' AND '2025-12-31' "
        "GROUP BY industry ORDER BY COUNT(*) DESC LIMIT 1"
    ),
}


def facts() -> dict[str, object]:
    """Evaluate every canonical query against the seeded database."""
    return {name: scalar(sql) for name, sql in FACTS.items()}


if __name__ == "__main__":
    print("Ground truth (computed from the seeded database)\n" + "=" * 52)
    for key, value in facts().items():
        print(f"  {key:<44} {value}")
