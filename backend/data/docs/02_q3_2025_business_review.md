# Q3 2025 Business Review

**Period covered:** 2025-07-01 to 2025-09-30
**Prepared by:** Strategy & Operations
**Presented:** 2025-10-09

## Headline

Q3 2025 was the worst retention quarter in company history. We lost more
customers in a single quarter than in the whole of 2024. New bookings were
roughly on plan, but they were almost entirely offset by churn, so net customer
growth was close to flat.

## What went wrong

Three causes account for the overwhelming majority of Q3 churn. They are ranked
here by the number of departing customers attributed to each.

### 1. The June 2025 forecast-accuracy regression

On 2025-06-18 we shipped a change to the demand model's seasonality handling.
It degraded forecast accuracy for customers with strong weekly seasonality —
predominantly **Retail** accounts. Mean absolute percentage error rose from
about 11% to about 19% for affected accounts, and stayed there for **five
weeks** before we identified and reverted it on 2025-07-24.

Customers noticed before we did. Several told us their planners had stopped
trusting the reorder recommendations and had gone back to spreadsheets. Trust,
once lost, did not come back inside the quarter — most of the accounts that
left over this cited the regression even though it had been fixed weeks before
they cancelled.

This is the single largest driver of Q3 churn.

### 2. Onboarding time for Enterprise accounts

Our target is a first usable forecast within 14 days of signature. In Q3 the
median for Enterprise accounts was **31 days**, and the 90th percentile was 58
days. The bottleneck was ERP data mapping: every Enterprise customer has a
bespoke schema, and we had exactly two solution engineers who could do the
mapping work.

Accounts that took longer than 30 days to reach first forecast churned at
roughly three times the rate of accounts that were live inside 14 days.

### 3. Price sensitivity in the Wholesale segment

The April 2025 list-price increase (Starter $299→$349, Growth $899→$999) hit
Wholesale hardest. That segment operates on thin margins and several accounts
had been renewing at a discount that expired in Q3. When the discount lapsed
and the new list price applied simultaneously, the effective increase for those
accounts was 25–40%.

Competitor undercutting was a secondary factor here but was rarely the primary
stated reason.

## What we did about it

| Action | Owner | Status as of 2026-01 |
|---|---|---|
| Revert seasonality change and add an accuracy regression test to CI | Data Science | Done, 2025-07-24 |
| Publish a weekly per-account forecast-accuracy report to customers | Product | Done, 2025-09 |
| Hire two additional solution engineers | Customer Success | Done, both started 2025-11 |
| Build a self-serve ERP mapping tool for the 6 most common schemas | Engineering | In progress, target Q2 2026 |
| Grandfather 2024 pricing for Wholesale accounts through 2026 | Sales | Done, 2025-10 |

## Q4 2025 result

Q4 churn fell substantially versus Q3, though it remained above the pre-Q3
baseline. Onboarding median for Enterprise dropped to 22 days. We do not
consider the onboarding problem solved until the self-serve mapping tool ships.
