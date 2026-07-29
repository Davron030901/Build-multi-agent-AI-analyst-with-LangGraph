"""F5 - Seed the SQLite database the data agent queries.

Design goals:

1. **Deterministic.** A fixed RNG seed plus explicit churn specs mean the
   numbers are identical on every machine, so the evaluation harness (F11) can
   assert exact ground-truth values.
2. **Consistent with the documents.** The narrative in `data/docs/` is only
   useful for multi-hop questions if the database agrees with it. Specifically:
     * Q3 2025 is the worst churn quarter ever, and exceeds all of 2024.
     * `forecast_accuracy` is the dominant Q3 2025 reason, concentrated in Retail.
     * `onboarding_delay` hits Enterprise; `price` hits Wholesale.
     * `forecast_accuracy` support tickets spike in June-July 2025.
     * Plan prices are 349 / 999 / 2499.
3. **Realistic shape.** Four tables with foreign keys, nullable churn columns,
   and a mix of recurring and one-off revenue - enough that text-to-SQL has to
   do real work (joins, date filters, GROUP BY) rather than SELECT *.

Run:  python -m ingestion.seed_db
"""

from __future__ import annotations

import random
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings

RNG_SEED = 42

# --- plan catalogue (matches 03_product_and_pricing.md, effective 2025-04-01) ---
PLANS = {
    "Starter": 349,
    "Growth": 999,
    "Enterprise": 2499,
}

# --- industry mix (matches 01_company_overview.md) ---
INDUSTRY_MIX = {
    "Manufacturing": 48,
    "Retail": 37,
    "Logistics": 31,
    "Wholesale": 24,
}  # 140 customers total

COUNTRIES = ["United States", "Germany", "United Kingdom", "Canada", "France", "Netherlands"]
COUNTRY_WEIGHTS = [0.42, 0.18, 0.16, 0.10, 0.08, 0.06]

TICKET_CATEGORIES = [
    "data_quality",
    "forecast_accuracy",
    "integration",
    "billing",
    "feature_request",
    "other",
]
PRIORITIES = ["P1", "P2", "P3", "P4"]

# Company-name generator parts - deterministic, no external data needed.
_PREFIX = [
    "Apex", "Borealis", "Cedar", "Delta", "Everest", "Falcon", "Granite", "Harbor",
    "Ironwood", "Juniper", "Kestrel", "Lakeside", "Meridian", "Northgate", "Orchard",
    "Pioneer", "Quarry", "Redwood", "Summit", "Timber", "Union", "Vantage", "Westfield",
    "Yellowstone", "Zenith", "Aurora", "Bluepeak", "Copperfield", "Dunbar", "Eastvale",
    "Fairmont", "Glenwood", "Highfield", "Ridgeway",
]
_SUFFIX = ["Industries", "Group", "Logistics", "Supply", "Distribution", "Works", "Partners", "Trading"]

# ---------------------------------------------------------------------------
# Churn plan. Explicit, not random, so the narrative is guaranteed.
# Each entry: (quarter_start, count, {reason: n}, {industry_bias: weight})
# ---------------------------------------------------------------------------
CHURN_PLAN: list[tuple[date, dict[str, int], str | None]] = [
    # ---- 2022: 4 ----
    (date(2022, 3, 1), {"low_usage": 2, "competitor": 1, "price": 1}, None),
    # ---- 2023: 6 ----
    (date(2023, 2, 1), {"low_usage": 2, "price": 1}, None),
    (date(2023, 8, 1), {"competitor": 1, "acquired_or_closed": 1, "low_usage": 1}, None),
    # ---- 2024: 11 total (Q3-2025 must exceed this whole year) ----
    (date(2024, 2, 1), {"low_usage": 2, "price": 1}, None),
    (date(2024, 5, 1), {"onboarding_delay": 1, "competitor": 1, "low_usage": 1}, None),
    (date(2024, 8, 1), {"price": 1, "low_usage": 1, "acquired_or_closed": 1}, None),
    (date(2024, 11, 1), {"competitor": 1, "onboarding_delay": 1}, None),
    # ---- 2025 ----
    (date(2025, 1, 1), {"low_usage": 2, "competitor": 1}, None),  # Q1 = 3
    (date(2025, 4, 1), {"low_usage": 1, "price": 2, "competitor": 1}, None),  # Q2 = 4
    # Q3 2025 = 14, the worst quarter in company history.
    (
        date(2025, 7, 1),
        {
            "forecast_accuracy": 6,  # dominant cause, Retail-heavy
            "onboarding_delay": 3,  # Enterprise
            "price": 3,  # Wholesale
            "low_usage": 1,
            "acquired_or_closed": 1,
        },
        "q3-2025",
    ),
    # Q4 2025 = 7, "fell substantially but above pre-Q3 baseline"
    (
        date(2025, 10, 1),
        {"forecast_accuracy": 2, "onboarding_delay": 1, "price": 2, "low_usage": 1, "competitor": 1},
        None,
    ),
]

# Industry bias for the Q3-2025 cohort, per the postmortem.
Q3_REASON_INDUSTRY = {
    "forecast_accuracy": "Retail",
    "price": "Wholesale",
    "onboarding_delay": "Manufacturing",
}
Q3_REASON_PLAN = {
    "onboarding_delay": "Enterprise",
    "price": "Starter",
}

SCHEMA = """
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS support_tickets;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS onboarding;
DROP TABLE IF EXISTS customers;

-- One row per customer account. churn_date IS NULL means still active.
CREATE TABLE customers (
    customer_id   INTEGER PRIMARY KEY,
    company_name  TEXT    NOT NULL,
    industry      TEXT    NOT NULL,  -- Manufacturing | Retail | Logistics | Wholesale
    country       TEXT    NOT NULL,
    plan          TEXT    NOT NULL,  -- Starter | Growth | Enterprise
    signup_date   TEXT    NOT NULL,  -- ISO date, YYYY-MM-DD
    churn_date    TEXT,              -- ISO date, NULL while active
    churn_reason  TEXT,              -- forecast_accuracy | onboarding_delay | price
                                     -- | competitor | acquired_or_closed | low_usage
    mrr           REAL    NOT NULL,  -- monthly recurring revenue, after discount
    discount_pct  REAL    NOT NULL DEFAULT 0,
    seats         INTEGER NOT NULL
);

-- Time from contract signature to the first usable forecast (see docs).
CREATE TABLE onboarding (
    customer_id             INTEGER PRIMARY KEY REFERENCES customers(customer_id),
    contract_date           TEXT    NOT NULL,
    first_forecast_date     TEXT,
    days_to_first_forecast  INTEGER
);

-- Both recurring subscription charges and one-off implementation fees.
CREATE TABLE orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    order_date  TEXT    NOT NULL,
    amount      REAL    NOT NULL,
    order_type  TEXT    NOT NULL,  -- subscription | implementation
    status      TEXT    NOT NULL   -- paid | pending | refunded
);

CREATE TABLE support_tickets (
    ticket_id        INTEGER PRIMARY KEY,
    customer_id      INTEGER NOT NULL REFERENCES customers(customer_id),
    created_date     TEXT    NOT NULL,
    category         TEXT    NOT NULL,
    priority         TEXT    NOT NULL,
    resolution_days  INTEGER,        -- whole days; same-day resolution = 0
    satisfaction     INTEGER         -- 1-5, NULL when not surveyed
);

CREATE INDEX idx_cust_churn    ON customers(churn_date);
CREATE INDEX idx_cust_industry ON customers(industry);
CREATE INDEX idx_ord_cust      ON orders(customer_id);
CREATE INDEX idx_ord_date      ON orders(order_date);
CREATE INDEX idx_tick_cust     ON support_tickets(customer_id);
CREATE INDEX idx_tick_date     ON support_tickets(created_date);
"""


def _build_customers(rng: random.Random) -> list[dict]:
    """Create the customer roster with industries, plans and signup dates."""
    names: set[str] = set()
    customers: list[dict] = []
    cid = 1000

    industries: list[str] = []
    for industry, count in INDUSTRY_MIX.items():
        industries.extend([industry] * count)
    rng.shuffle(industries)

    for industry in industries:
        cid += 1
        # Unique company name.
        while True:
            name = f"{rng.choice(_PREFIX)} {rng.choice(_SUFFIX)}"
            if name not in names:
                names.add(name)
                break

        # Plan mix: Growth is the volume tier, Enterprise the revenue tier.
        plan = rng.choices(["Starter", "Growth", "Enterprise"], weights=[0.34, 0.45, 0.21])[0]
        # Wholesale skews cheaper and more discounted (docs: most price-sensitive).
        if industry == "Wholesale" and rng.random() < 0.45:
            plan = "Starter"

        discount = 0.0
        if industry == "Wholesale":
            discount = rng.choice([0, 10, 15, 20, 20, 25])
        elif rng.random() < 0.3:
            discount = rng.choice([0, 5, 10, 15])

        list_price = PLANS[plan]
        mrr = round(list_price * (1 - discount / 100), 2)

        signup = date(2019, 6, 1) + timedelta(days=rng.randint(0, (date(2025, 9, 1) - date(2019, 6, 1)).days))

        seats = {"Starter": rng.randint(2, 6), "Growth": rng.randint(5, 25), "Enterprise": rng.randint(20, 120)}[plan]

        customers.append(
            {
                "customer_id": cid,
                "company_name": name,
                "industry": industry,
                "country": rng.choices(COUNTRIES, weights=COUNTRY_WEIGHTS)[0],
                "plan": plan,
                "signup_date": signup,
                "churn_date": None,
                "churn_reason": None,
                "mrr": mrr,
                "discount_pct": float(discount),
                "seats": seats,
            }
        )
    return customers


def _apply_churn(rng: random.Random, customers: list[dict]) -> None:
    """Mark customers as churned according to CHURN_PLAN.

    Selection is biased so the reason codes line up with the industry/plan story
    in the documents, and every churned account signed up before it churned.
    """
    available = list(customers)

    for quarter_start, reasons, tag in CHURN_PLAN:
        quarter_end = quarter_start + timedelta(days=89)
        for reason, count in reasons.items():
            for _ in range(count):
                want_industry = Q3_REASON_INDUSTRY.get(reason) if tag == "q3-2025" else None
                want_plan = Q3_REASON_PLAN.get(reason) if tag == "q3-2025" else None

                # `want_industry` / `want_plan` are bound as defaults rather
                # than captured: this closure is consumed inside the same
                # iteration today, but a late-binding closure defined in a loop
                # is one refactor away from silently ranking against the wrong
                # cohort, and the seed's whole value is being reproducible.
                def score(c: dict, industry=want_industry, plan=want_plan) -> tuple:
                    """Rank candidates: right industry/plan first, then longest tenure."""
                    return (
                        0 if (industry and c["industry"] == industry) else 1,
                        0 if (plan and c["plan"] == plan) else 1,
                        c["signup_date"],
                    )

                # Must have signed up at least 60 days before churning.
                eligible = [
                    c
                    for c in available
                    if c["churn_date"] is None
                    and c["signup_date"] <= quarter_start - timedelta(days=60)
                ]
                if not eligible:
                    continue
                eligible.sort(key=score)
                # Take from the best-matching third to keep some variety.
                pool = eligible[: max(1, len(eligible) // 3)]
                chosen = rng.choice(pool)

                chosen["churn_date"] = quarter_start + timedelta(days=rng.randint(0, (quarter_end - quarter_start).days))
                chosen["churn_reason"] = reason
                available.remove(chosen)


def _build_onboarding(rng: random.Random, customers: list[dict]) -> list[dict]:
    """Time-to-first-forecast, with the documented Enterprise bottleneck."""
    rows = []
    for c in customers:
        contract = c["signup_date"]
        if c["plan"] == "Enterprise":
            # Docs: 2025 Enterprise median 31 days, P90 58.
            days = int(rng.triangular(12, 58, 29))
        elif c["plan"] == "Growth":
            days = int(rng.triangular(5, 34, 13))
        else:
            days = int(rng.triangular(2, 21, 7))

        # Accounts that churned for onboarding_delay took markedly longer.
        if c["churn_reason"] == "onboarding_delay":
            days = int(rng.triangular(34, 72, 48))

        # A few accounts never reached a first forecast at all.
        if c["churn_reason"] == "low_usage" and rng.random() < 0.35:
            rows.append(
                {
                    "customer_id": c["customer_id"],
                    "contract_date": contract,
                    "first_forecast_date": None,
                    "days_to_first_forecast": None,
                }
            )
            continue

        rows.append(
            {
                "customer_id": c["customer_id"],
                "contract_date": contract,
                "first_forecast_date": contract + timedelta(days=days),
                "days_to_first_forecast": days,
            }
        )
    return rows


def _build_orders(rng: random.Random, customers: list[dict]) -> list[dict]:
    """Monthly subscription charges for 2024-2025, plus one-off implementations."""
    orders: list[dict] = []
    oid = 50000
    window_start = date(2024, 1, 1)
    window_end = date(2025, 12, 31)

    for c in customers:
        # --- one-off implementation fee, billed near signup ---
        if c["plan"] in ("Growth", "Enterprise") and rng.random() < 0.75:
            impl_date = c["signup_date"] + timedelta(days=rng.randint(3, 30))
            if window_start <= impl_date <= window_end:
                oid += 1
                base = 12000 if c["plan"] == "Enterprise" else 4500
                orders.append(
                    {
                        "order_id": oid,
                        "customer_id": c["customer_id"],
                        "order_date": impl_date,
                        "amount": round(base * rng.uniform(0.55, 1.15), 2),
                        "order_type": "implementation",
                        "status": "paid",
                    }
                )

        # --- monthly subscription charges while the account is live ---
        cursor = max(window_start, c["signup_date"].replace(day=1))
        stop = min(window_end, c["churn_date"] or window_end)
        while cursor <= stop:
            oid += 1
            status = "paid"
            r = rng.random()
            if r < 0.03:
                status = "pending"
            elif r < 0.045:
                status = "refunded"
            orders.append(
                {
                    "order_id": oid,
                    "customer_id": c["customer_id"],
                    "order_date": cursor,
                    "amount": c["mrr"],
                    "order_type": "subscription",
                    "status": status,
                }
            )
            # advance one month
            cursor = (cursor.replace(day=28) + timedelta(days=7)).replace(day=1)

    return orders


def _build_tickets(rng: random.Random, customers: list[dict]) -> list[dict]:
    """Support tickets, with a forecast_accuracy spike in June-July 2025."""
    tickets: list[dict] = []
    tid = 900000
    regression_start = date(2025, 6, 18)
    regression_end = date(2025, 7, 24)

    for c in customers:
        live_from = max(c["signup_date"], date(2024, 1, 1))
        live_to = c["churn_date"] or date(2025, 12, 31)
        if live_to <= live_from:
            continue

        span_days = (live_to - live_from).days
        # Bigger accounts file more tickets.
        rate = {"Starter": 0.010, "Growth": 0.018, "Enterprise": 0.032}[c["plan"]]
        n = max(0, int(rng.gauss(span_days * rate, 2)))

        for _ in range(n):
            created = live_from + timedelta(days=rng.randint(0, span_days))
            category = rng.choices(TICKET_CATEGORIES, weights=[0.22, 0.18, 0.24, 0.10, 0.16, 0.10])[0]

            # During the regression window, Retail accounts overwhelmingly
            # complain about forecast accuracy.
            if regression_start <= created <= regression_end:
                if (c["industry"] == "Retail" and rng.random() < 0.75) or rng.random() < 0.45:
                    category = "forecast_accuracy"

            priority = rng.choices(PRIORITIES, weights=[0.08, 0.27, 0.45, 0.20])[0]
            if category == "forecast_accuracy" and rng.random() < 0.3:
                priority = "P2"

            res_days = {
                "P1": max(0, int(rng.triangular(0, 2, 0))),
                "P2": max(0, int(rng.triangular(0, 5, 2))),
                "P3": max(0, int(rng.triangular(0, 9, 4))),
                "P4": max(0, int(rng.triangular(1, 30, 12))),
            }[priority]

            tid += 1
            tickets.append(
                {
                    "ticket_id": tid,
                    "customer_id": c["customer_id"],
                    "created_date": created,
                    "category": category,
                    "priority": priority,
                    "resolution_days": res_days,
                    "satisfaction": rng.choice([None, 1, 2, 3, 4, 4, 5, 5]),
                }
            )

    tickets.sort(key=lambda t: t["created_date"])
    for i, t in enumerate(tickets):
        t["ticket_id"] = 900001 + i
    return tickets


def _iso(value):
    return value.isoformat() if isinstance(value, date) else value


def seed(db_path: Path | None = None, quiet: bool = False) -> Path:
    """Build the database from scratch. Idempotent - drops and recreates tables."""
    settings = get_settings()
    path = Path(db_path or settings.sqlite_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    rng = random.Random(RNG_SEED)

    customers = _build_customers(rng)
    _apply_churn(rng, customers)
    onboarding = _build_onboarding(rng, customers)
    orders = _build_orders(rng, customers)
    tickets = _build_tickets(rng, customers)

    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT INTO customers (customer_id, company_name, industry, country, plan, "
            "signup_date, churn_date, churn_reason, mrr, discount_pct, seats) "
            "VALUES (:customer_id,:company_name,:industry,:country,:plan,:signup_date,"
            ":churn_date,:churn_reason,:mrr,:discount_pct,:seats)",
            [{k: _iso(v) for k, v in c.items()} for c in customers],
        )
        conn.executemany(
            "INSERT INTO onboarding (customer_id, contract_date, first_forecast_date, "
            "days_to_first_forecast) VALUES (:customer_id,:contract_date,"
            ":first_forecast_date,:days_to_first_forecast)",
            [{k: _iso(v) for k, v in o.items()} for o in onboarding],
        )
        conn.executemany(
            "INSERT INTO orders (order_id, customer_id, order_date, amount, order_type, status) "
            "VALUES (:order_id,:customer_id,:order_date,:amount,:order_type,:status)",
            [{k: _iso(v) for k, v in o.items()} for o in orders],
        )
        conn.executemany(
            "INSERT INTO support_tickets (ticket_id, customer_id, created_date, category, "
            "priority, resolution_days, satisfaction) VALUES (:ticket_id,:customer_id,"
            ":created_date,:category,:priority,:resolution_days,:satisfaction)",
            [{k: _iso(v) for k, v in t.items()} for t in tickets],
        )
        conn.commit()
    finally:
        conn.close()

    if not quiet:
        _report(path)
    return path


def _report(path: Path) -> None:
    """Print the facts the documents claim, straight from the seeded data."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    q = lambda sql: conn.execute(sql).fetchall()  # noqa: E731

    print(f"\nSeeded {path}")
    for table in ("customers", "onboarding", "orders", "support_tickets"):
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table:<16} {n:>6} rows")

    print("\nConsistency checks against data/docs/:")
    q3 = conn.execute(
        "SELECT COUNT(*) FROM customers WHERE churn_date BETWEEN '2025-07-01' AND '2025-09-30'"
    ).fetchone()[0]
    y2024 = conn.execute(
        "SELECT COUNT(*) FROM customers WHERE churn_date BETWEEN '2024-01-01' AND '2024-12-31'"
    ).fetchone()[0]
    print(f"  Q3-2025 churn = {q3}, all of 2024 = {y2024}  -> Q3 worse than 2024: {q3 > y2024}")

    print("  Q3-2025 churn by reason:")
    for row in q(
        "SELECT churn_reason, COUNT(*) n FROM customers "
        "WHERE churn_date BETWEEN '2025-07-01' AND '2025-09-30' "
        "GROUP BY churn_reason ORDER BY n DESC"
    ):
        print(f"      {row['churn_reason']:<20} {row['n']}")

    print("  Q3-2025 forecast_accuracy churn by industry:")
    for row in q(
        "SELECT industry, COUNT(*) n FROM customers "
        "WHERE churn_reason='forecast_accuracy' "
        "AND churn_date BETWEEN '2025-07-01' AND '2025-09-30' "
        "GROUP BY industry ORDER BY n DESC"
    ):
        print(f"      {row['industry']:<20} {row['n']}")

    active, mrr = conn.execute(
        "SELECT COUNT(*), ROUND(SUM(mrr),2) FROM customers WHERE churn_date IS NULL"
    ).fetchone()
    print(f"  active customers = {active}, total active MRR = ${mrr:,.2f}")
    conn.close()


if __name__ == "__main__":
    seed()
