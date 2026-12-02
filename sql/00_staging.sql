-- Staging views over the raw CSVs (DuckDB). Paths are relative to the repo root.
CREATE OR REPLACE VIEW customers     AS SELECT * FROM read_csv_auto('data/customers.csv');
CREATE OR REPLACE VIEW subscriptions AS SELECT * FROM read_csv_auto('data/subscriptions.csv');
CREATE OR REPLACE VIEW usage_events  AS SELECT * FROM read_csv_auto('data/usage_events.csv');

-- One row per customer with Day-14 core-feature adoption flag and lifetime facts
CREATE OR REPLACE VIEW customer_facts AS
WITH first_core AS (
    SELECT customer_id, MIN(event_date) AS first_core_date
    FROM usage_events
    WHERE feature = 'automations'
    GROUP BY customer_id
),
lifetime AS (
    SELECT customer_id,
           COUNT(*)                                   AS months_billed,
           SUM(mrr_usd)                               AS lifetime_revenue,
           MAX(CASE WHEN month_status = 'churned' THEN billing_month END) AS churn_month,
           ARG_MAX(mrr_usd, billing_month)            AS current_mrr
    FROM subscriptions
    GROUP BY customer_id
)
SELECT c.*,
       fc.first_core_date,
       COALESCE(DATE_DIFF('day', c.signup_date, fc.first_core_date) <= 14, FALSE) AS adopted_core_d14,
       l.months_billed, l.lifetime_revenue, l.churn_month, l.current_mrr,
       l.churn_month IS NOT NULL AS is_churned
FROM customers c
LEFT JOIN first_core fc USING (customer_id)
LEFT JOIN lifetime  l  USING (customer_id);
