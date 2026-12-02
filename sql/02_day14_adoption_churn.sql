-- Churn by Day-14 core-feature adoption, for customers with >= 3 months of tenure window.
WITH eligible AS (
    SELECT *,
           churn_month IS NOT NULL
             AND DATE_DIFF('month', DATE_TRUNC('month', signup_date), churn_month) <= 2 AS churned_by_m3
    FROM customer_facts
    WHERE signup_date <= DATE '2026-07-31'
)
SELECT CASE WHEN adopted_core_d14 THEN 'Adopted by Day 14' ELSE 'Not adopted by Day 14' END AS segment,
       COUNT(*)                                              AS customers,
       ROUND(100.0 * AVG(churned_by_m3::INT), 1)             AS churn_rate_first_3m_pct,
       ROUND(100.0 * AVG(is_churned::INT), 1)                AS churn_rate_to_date_pct,
       ROUND(AVG(months_billed), 1)                          AS avg_tenure_months
FROM eligible
GROUP BY 1
ORDER BY 1;
