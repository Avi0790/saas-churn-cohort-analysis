-- LTV:CAC by acquisition channel and plan. LTV = ARPA * gross margin / monthly logo churn.
WITH seg AS (
    SELECT cf.acquisition_channel, cf.plan,
           COUNT(*)                                 AS customers,
           AVG(cf.cac_usd)                          AS avg_cac,
           SUM(cf.lifetime_revenue) / SUM(cf.months_billed) AS arpa,
           SUM(cf.is_churned::INT) * 1.0 / SUM(cf.months_billed) AS monthly_churn
    FROM customer_facts cf
    GROUP BY 1, 2
)
SELECT acquisition_channel, plan, customers,
       ROUND(avg_cac, 0)                                  AS avg_cac,
       ROUND(arpa, 2)                                     AS arpa,
       ROUND(100 * monthly_churn, 2)                      AS monthly_churn_pct,
       ROUND(arpa * 0.80 / monthly_churn, 0)              AS ltv,           -- 80% gross margin assumption
       ROUND(arpa * 0.80 / monthly_churn / avg_cac, 2)    AS ltv_to_cac,
       RANK() OVER (ORDER BY arpa * 0.80 / monthly_churn / avg_cac DESC) AS ltv_cac_rank
FROM seg
ORDER BY ltv_to_cac DESC;
