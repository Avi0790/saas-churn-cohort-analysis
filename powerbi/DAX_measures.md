# Power BI build guide

Import `dim_customer.csv` and `fact_subscriptions.csv` (both in this folder), then relate
`dim_customer[customer_id]` 1 → * `fact_subscriptions[customer_id]`. Mark a date table on `billing_month`.

## Measures

```DAX
MRR = SUM ( fact_subscriptions[mrr_usd] )

Churned MRR =
CALCULATE ( [MRR], fact_subscriptions[month_status] = "churned" )

MRR Churn % = DIVIDE ( [Churned MRR], [MRR] )

Paying Customers = DISTINCTCOUNT ( fact_subscriptions[customer_id] )

Logo Churn % =
DIVIDE (
    CALCULATE ( [Paying Customers], fact_subscriptions[month_status] = "churned" ),
    [Paying Customers]
)

ARPA = DIVIDE ( [MRR], [Paying Customers] )

Avg CAC = AVERAGE ( dim_customer[cac_usd] )

LTV = DIVIDE ( [ARPA] * 0.80, [Logo Churn %] )      -- 80% gross margin assumption

LTV to CAC = DIVIDE ( [LTV], [Avg CAC] )

At-Risk ARR =
CALCULATE (
    SUM ( dim_customer[current_mrr] ) * 12,
    dim_customer[is_churned] = FALSE (),
    dim_customer[adopted_core_d14] = FALSE ()
)
```

## Report pages

1. **Executive overview**: KPI cards (MRR, MRR Churn %, LTV to CAC, At-Risk ARR), MRR/churn combo chart by month.
2. **Cohorts**: matrix of `outputs/cohort_retention.csv` (rows = cohort_month, columns = month_number,
   values = retention_pct) with conditional-format background color.
3. **Unit economics**: LTV to CAC by acquisition_channel × plan (clustered bar), slicers for region and company_size.
4. **At-risk segments**: table from `outputs/at_risk_accounts.csv` filtered to risk_tier = High/Medium,
   sorted by current_mrr.
