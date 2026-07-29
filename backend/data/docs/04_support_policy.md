# Support Policy & SLA

**Last updated:** 2025-11-20
**Document owner:** Customer Success
**Classification:** Internal — customer-facing summary published separately

## Support tiers by plan

| Plan | Tier | Channels | Hours |
|---|---|---|---|
| Starter | Standard | Email, help centre | Business hours, Mon–Fri |
| Growth | Priority | Email, chat | Extended hours, Mon–Sat |
| Enterprise | Dedicated | Email, chat, phone, private Slack | 24×7 |

## Priority definitions and response targets

| Priority | Definition | First response target | Resolution target |
|---|---|---|---|
| P1 | Platform down, or forecasts unavailable for all users at an account | 1 hour | 8 hours |
| P2 | Major feature broken; a workaround exists | 4 hours | 2 business days |
| P3 | Minor defect, cosmetic issue, or question | 1 business day | 5 business days |
| P4 | Feature request or documentation gap | 3 business days | No commitment |

Response targets are measured from ticket creation, not from first human read.

## Ticket categories

Every ticket is tagged with exactly one category:

- **data_quality** — the customer's ingested data is wrong, stale, or incomplete
- **forecast_accuracy** — the customer disputes the model's output
- **integration** — ERP connector or API problems
- **billing** — invoices, plan changes, payment methods
- **feature_request** — wants something we do not do
- **other**

`forecast_accuracy` is the category we watch most closely. A sustained rise in
that category is the earliest leading indicator we have of churn risk — it rose
sharply in June–July 2025 and preceded the Q3 churn spike described in
`02_q3_2025_business_review.md` by roughly six weeks.

## Escalation

Any P1 open longer than 4 hours automatically escalates to the on-call
engineering lead. Any account with three or more P1 tickets in a rolling 30-day
window triggers a mandatory executive review with the account's CSM.

## Known measurement caveat

Resolution time is recorded in whole days, and tickets resolved on the same day
they were opened are recorded as 0 days. Any average resolution figure
therefore under-reports slightly relative to a true hours-based measure. This is
a known limitation of the current ticketing schema and is scheduled to be fixed
when we migrate ticketing systems in 2026.
