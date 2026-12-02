# SaaS Customer Churn & Retention Cohort Analysis

**Tools:** SQL (DuckDB: CTEs, window functions) · Python (pandas, seaborn) · Power BI

Which customers of a B2B SaaS product churn, and when? This project builds monthly retention cohorts, measures
how much early product adoption matters, breaks down unit economics by acquisition channel, and flags at-risk
accounts that a customer-success team could act on.

> **Data note:** the dataset is synthetic. `src/generate_data.py` simulates 6,000 accounts, 52K monthly
> subscription rows and 234K usage events (Jan 2025 – Oct 2026). It is seeded, so every number below can be reproduced.

## Key findings

| Metric | Result |
|---|---|
| Subscription + usage records queried | 286,378 |
| First-3-month churn, accounts that **did not** use the core feature (automations) by Day 14 | **26.1%** |
| First-3-month churn, accounts that **did** | 10.9% |
| Monthly logo churn, non-adopters vs adopters | 7.9% vs 3.3% |
| Average gross MRR churn (last 6 months) | 3.2% |
| Active at-risk accounts (no Day-14 adoption) | 1,196, carrying $2.17M ARR |
| Projected ARR recovered by a Day-14 onboarding nudge* | **~$159K / year** |

\*If a nudge moves 25% of at-risk non-adopters into the adopter churn curve (assumption in `src/run_analysis.py`).

- Accounts that miss core-feature adoption in the first two weeks churn **2.4×** as fast in their first quarter.
- Organic and Partner Pro accounts have the best LTV:CAC. Starter accounts from paid channels never pay back their CAC (LTV:CAC < 1).

![Cohort retention](outputs/figures/cohort_retention_heatmap.png)
![Day-14 adoption vs churn](outputs/figures/day14_adoption_churn.png)
![MRR churn trend](outputs/figures/mrr_churn_trend.png)

## Recommendation

Trigger an in-app checklist and a CSM email on Day 3 and Day 10 for any account that hasn't created its first
automation. Prioritise accounts in the top MRR quartile (`mrr_quartile = 1` in `at_risk_accounts.csv`).

## Project structure

```
data/                  raw CSVs (customers, subscriptions, usage_events)
sql/
  00_staging.sql       views + customer_facts (Day-14 adoption flag)
  01_cohort_retention.sql   cohort x month retention (FIRST_VALUE window)
  02_day14_adoption_churn.sql
  03_mrr_churn.sql     MRR movement, LAG + 3-month rolling avg
  04_ltv_cac.sql       LTV:CAC by channel x plan (RANK)
  05_at_risk_accounts.sql   risk tiers + NTILE MRR quartiles
src/
  generate_data.py     synthetic data generator (seeded)
  run_analysis.py      runs SQL in DuckDB, exports tables, charts, summary.json
outputs/               query results, figures, summary.json
powerbi/               model tables + DAX measures and page layout for the dashboard
```

## Run it

```bash
pip install -r requirements.txt
python src/generate_data.py    # optional: data is already committed
python src/run_analysis.py
```

## Power BI dashboard

`powerbi/DAX_measures.md` lists the data model, DAX measures (MRR churn %, LTV:CAC, at-risk ARR) and the
four report pages. Load `powerbi/*.csv` and `outputs/*.csv` into Power BI Desktop to build it.
