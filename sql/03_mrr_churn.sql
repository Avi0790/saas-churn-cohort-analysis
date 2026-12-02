-- Monthly MRR movement: starting MRR, churned MRR, gross MRR churn rate (LAG window).
WITH monthly AS (
    SELECT billing_month,
           SUM(mrr_usd)                                                     AS mrr,
           SUM(CASE WHEN month_status = 'churned' THEN mrr_usd ELSE 0 END)  AS churned_mrr,
           COUNT(*)                                                         AS paying_customers,
           SUM(CASE WHEN month_status = 'churned' THEN 1 ELSE 0 END)        AS churned_customers
    FROM subscriptions
    GROUP BY billing_month
)
SELECT billing_month, mrr, churned_mrr, paying_customers, churned_customers,
       LAG(mrr) OVER (ORDER BY billing_month)                                    AS prev_mrr,
       ROUND(100.0 * churned_mrr / NULLIF(mrr, 0), 2)                           AS mrr_churn_pct,
       ROUND(100.0 * churned_customers / NULLIF(paying_customers, 0), 2)        AS logo_churn_pct,
       ROUND(AVG(100.0 * churned_mrr / NULLIF(mrr, 0))
             OVER (ORDER BY billing_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS mrr_churn_3m_avg
FROM monthly
ORDER BY billing_month;
