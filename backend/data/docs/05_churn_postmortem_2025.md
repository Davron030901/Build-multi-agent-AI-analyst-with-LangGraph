# Churn Postmortem — Full Year 2025

**Last updated:** 2026-01-22
**Prepared by:** Strategy & Operations, with Data Science
**Classification:** Internal

## Purpose

`02_q3_2025_business_review.md` covers a single quarter. This document is the
full-year view and is the canonical reference for **why** customers left in
2025 and what each reason code means.

## Churn reason taxonomy

Every departing account is assigned exactly one primary reason code by its CSM
during the offboarding call. The six codes are:

| Code | Meaning |
|---|---|
| `forecast_accuracy` | The customer stopped trusting the model's output |
| `onboarding_delay` | Took too long to reach a first usable forecast |
| `price` | Cost, price increase, or expiring discount |
| `competitor` | Explicitly moved to a named competitor |
| `acquired_or_closed` | Company was acquired or ceased trading — not addressable |
| `low_usage` | Never adopted the product; low or no logins |

`acquired_or_closed` is tracked separately in all retention reporting because it
is not something product or CS can influence. Analyses that quote an
"addressable churn" figure exclude it.

## The three dominant causes in 2025

### forecast_accuracy — the June regression

The 2025-06-18 seasonality change degraded MAPE from ~11% to ~19% for accounts
with strong weekly seasonality, overwhelmingly **Retail**. It ran for five weeks
before the 2025-07-24 revert.

The damage was disproportionate to the duration. Forecasting is a trust product:
a planner who is burned once reverts to spreadsheets and does not come back
just because a dashboard says accuracy recovered. Median time from the
regression to cancellation was about nine weeks, which is why Q3 absorbed the
damage from a Q2 defect.

**Fix shipped:** accuracy regression tests in CI (2025-07), and a weekly
per-account accuracy report sent to customers (2025-09) so a future regression
is visible to us and to them at the same time.

### onboarding_delay — ERP mapping was a two-person bottleneck

Target time-to-first-forecast is 14 days. 2025 Enterprise median was 31 days;
P90 was 58 days. Accounts live within 14 days churned at roughly a third the
rate of accounts that took over 30 days.

The cause was capacity, not process: every Enterprise ERP has a bespoke schema
and only two solution engineers could do the mapping.

**Fix shipped:** two additional solution engineers started 2025-11.
**Fix in progress:** self-serve mapping tool for the six most common schemas,
targeted Q2 2026.

### price — the April increase collided with expiring discounts

The 2025-04-01 list increase (Starter +16.7%, Growth +11.1%, Enterprise +13.6%)
was reasonable in isolation. The failure was that discounts expire
automatically at renewal, so a Wholesale account on a 20% discount renewing in
Q3 saw an effective increase near 39%.

**Fix shipped:** Wholesale grandfathered at 2024 pricing through 2026 (Oct
2025), and any renewal with a combined increase above 20% must now be staged
over two cycles.

## Secondary causes

`low_usage` is a steady background rate concentrated in Starter accounts that
never upgraded. `competitor` was rarely the *primary* reason — in most exit
interviews where a competitor was named, the customer had already decided to
leave for one of the three reasons above, and the competitor was where they
went rather than why they left.

## What we would do differently

1. **Ship the accuracy regression test before the model change, not after.**
   The regression was detectable in offline backtests; nothing was watching.
2. **Treat time-to-first-forecast as a churn metric, not an ops metric.** It sat
   on the CS dashboard, not the leadership dashboard, for the whole of H1.
3. **Never let a price increase and a discount expiry land in the same
   renewal.** The combined effect, not the list change, is what customers feel.

## Caveat on any headline churn number

Reason codes are assigned by a human during an offboarding call, and accounts
that leave without an offboarding call carry no reason code. Any breakdown by
reason therefore covers only the subset with a recorded code. Always state the
denominator when quoting these figures.
