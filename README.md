# SaaS Customer Churn & Retention Cohort Analysis

![tests](https://github.com/Avi0790/saas-churn-cohort-analysis/actions/workflows/tests.yml/badge.svg)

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
| Same comparison, holding plan, channel, company size and region fixed | 25.5% vs 11.2% |
| Monthly logo churn, non-adopters vs adopters | 7.9% vs 3.3% |
| Average gross MRR churn (last 6 months) | 3.2% |
| Active at-risk accounts (no Day-14 adoption) | 1,196, carrying $2.17M ARR |
| Projected ARR recovered by a Day-14 onboarding nudge* | **~$159K / year** |

\*If a nudge moves 25% of at-risk non-adopters into the adopter churn curve (assumption in `src/run_analysis.py`).

- **The gap isn't just a different mix of accounts.** Adopters are more often on Pro, so I checked with a logistic
  regression that holds plan, channel, company size and region fixed. The gap barely moves (2.3× instead of 2.4×).
  It is still observational: only the A/B test recommended below can show that a nudge *causes* less churn.
- MRR churn here is churned MRR over the same month's MRR. Measured over the previous month's MRR, the more common
  definition, the six-month average is 3.3% instead of 3.2%.
- Accounts that miss core-feature adoption in the first two weeks churn **2.4×** as fast in their first quarter.
- Organic and Partner Pro accounts have the best LTV:CAC. Starter accounts from paid channels never pay back their CAC (LTV:CAC < 1).

![Cohort retention](outputs/figures/cohort_retention_heatmap.png)
![Day-14 adoption vs churn](outputs/figures/day14_adoption_churn.png)
![MRR churn trend](outputs/figures/mrr_churn_trend.png)

## What I'd recommend

1. **Make the core feature the goal of onboarding.** Accounts that hadn't set up their first automation by Day 14
   churned 2.4x as often in their first three months (26.1% vs 10.9%). I'd send an in-app checklist and a CSM email
   on Day 3 and Day 10 to any account that hasn't done it yet.
2. **Start with the biggest accounts.** 1,196 active accounts ($2.17M ARR) are at risk. Work the top MRR quartile
   first (`mrr_quartile = 1` in `at_risk_accounts.csv`). If 25% of them adopt after the nudge and then churn
   like adopters do, about $159K of ARR stays that would otherwise churn within a year.
3. **Move acquisition spend toward Organic and Partner, away from Outbound Sales on low plans.** Organic and Partner
   Pro accounts return 18-55x their acquisition cost. Outbound Sales on the Starter plan returns 0.15x, so it never
   pays back.
4. **Measure it properly.** Run the nudge as an A/B test (nudge vs no nudge) and track Day-14 adoption and
   90-day logo churn, so the result is causal and not just a correlation.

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

pip install -r requirements-dev.txt && python -m pytest
```

## Power BI dashboard

The dashboard was built in the Power BI service on a semantic model loaded from
`powerbi/churn_powerbi_data.xlsx`. Full export: [`powerbi/SaaS_Churn_Retention_Dashboard.pdf`](powerbi/SaaS_Churn_Retention_Dashboard.pdf).

**Executive Overview:** KPI cards, a billing-month range filter, MRR trend, MRR vs logo churn, LTV:CAC by channel and plan (log scale), first-3-month churn by Day-14 adoption

![Executive Overview](powerbi/screenshots/executive_overview.png)

**Cohorts & At-Risk:** monthly cohort retention heatmap, and at-risk MRR by risk tier, plan and channel with filters for each

![Cohorts and At-Risk](powerbi/screenshots/cohorts_at_risk.png)

### Power BI Desktop project (optional)

`powerbi/ChurnDashboard.pbip` is a Power BI project (TMDL semantic model + PBIR report), generated by
`powerbi/build_pbip.py`. It has four pages:

1. **Executive Overview**: KPI cards (latest MRR, avg monthly MRR churn, LTV:CAC, at-risk ARR), MRR by month, MRR and logo churn trend
2. **Cohort Retention**: cohort × month retention matrix
3. **Unit Economics**: LTV:CAC by acquisition channel and plan, plan/region slicers, churn by Day-14 adoption
4. **At-Risk Accounts**: filterable list of active accounts by risk tier and MRR quartile

**To open:** clone the repo, open `powerbi/ChurnDashboard.pbip` in Power BI Desktop (Windows), and click **Refresh**.
The tables load straight from this repo's CSVs on GitHub; if asked how to connect, choose *Anonymous*.
DAX measures are listed in `powerbi/DAX_measures.md`.
