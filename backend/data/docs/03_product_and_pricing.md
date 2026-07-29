# Product & Pricing

**Last updated:** 2025-10-02
**Document owner:** Product
**Classification:** Internal — pricing figures are current list prices

## Plans

We sell three subscription plans. Prices below are per-account per-month list
prices, effective 2025-04-01.

| Plan | List price / month | SKU forecast limit | Forecast horizon | API access | Support tier |
|---|---|---|---|---|---|
| Starter | $349 | 500 SKUs | 4 weeks | Read-only | Standard |
| Growth | $999 | 5,000 SKUs | 8 weeks | Read + write | Priority |
| Enterprise | $2,499 | Unlimited | 12 weeks | Read + write + webhooks | Dedicated CSM |

### Price history

Prices rose on **2025-04-01**:

- Starter: $299 → $349 (+16.7%)
- Growth: $899 → $999 (+11.1%)
- Enterprise: $2,199 → $2,499 (+13.6%)

This was the first increase since 2022. As documented in
`02_q3_2025_business_review.md`, it landed badly in the Wholesale segment
because it coincided with expiring renewal discounts. Wholesale accounts have
been grandfathered at 2024 pricing through the end of 2026.

## What is included in every plan

- Demand forecasting model with weekly retraining
- Reorder point and safety-stock recommendations
- ERP connectors for SAP, NetSuite, Dynamics 365, and Odoo
- CSV import/export
- SOC 2 Type II compliance
- 99.5% uptime SLA

## What is not included

- Implementation and ERP data-mapping services. These are billed separately as
  one-off orders, typically $2,500–$12,000 depending on schema complexity.
  Implementation revenue is **not** counted in MRR.
- Custom model development.
- On-premise deployment (we are cloud-only).

## Plan mix

Growth is our volume tier and Enterprise is our revenue tier. Starter functions
mostly as a land-and-expand entry point — historically about 40% of Starter
accounts upgrade to Growth within 12 months, and Starter accounts that do *not*
upgrade churn at a noticeably higher rate than those that do.

## Discounting policy

Sales may discount up to 15% without approval, up to 25% with VP approval, and
beyond 25% only with CEO approval. Discounts are granted for a fixed term
(usually 12 months) and expire automatically at renewal.

The automatic expiry is what produced the Q3 2025 Wholesale problem: an account
on a 20% discount that expires in the same quarter as a 11% list-price increase
experiences an effective price rise of about 39%. Sales is now required to flag
any renewal where the combined increase exceeds 20% so it can be staged over
two renewal cycles.
