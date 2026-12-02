-- Monthly signup cohorts x months since signup -> % of cohort still paying.
WITH cohort_members AS (
    SELECT customer_id, DATE_TRUNC('month', signup_date) AS cohort_month
    FROM customers
),
activity AS (
    SELECT cm.cohort_month,
           DATE_DIFF('month', cm.cohort_month, s.billing_month) AS month_number,
           COUNT(DISTINCT s.customer_id) AS active_customers
    FROM subscriptions s
    JOIN cohort_members cm USING (customer_id)
    GROUP BY 1, 2
)
SELECT cohort_month,
       month_number,
       active_customers,
       FIRST_VALUE(active_customers) OVER w                       AS cohort_size,
       ROUND(100.0 * active_customers / FIRST_VALUE(active_customers) OVER w, 1) AS retention_pct
FROM activity
WINDOW w AS (PARTITION BY cohort_month ORDER BY month_number)
ORDER BY cohort_month, month_number;
