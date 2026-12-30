-- Active accounts flagged at-risk: no core adoption by Day 14 and/or falling usage.
WITH usage_30d AS (
    SELECT customer_id,
           SUM(CASE WHEN event_date >= DATE '2026-10-01' THEN event_count ELSE 0 END) AS events_last_30d,
           SUM(CASE WHEN event_date >= DATE '2026-09-01' AND event_date < DATE '2026-10-01'
                    THEN event_count ELSE 0 END)                                        AS events_prior_30d
    FROM usage_events
    GROUP BY customer_id
),
active AS (
    SELECT cf.*, COALESCE(u.events_last_30d, 0) AS events_last_30d, COALESCE(u.events_prior_30d, 0) AS events_prior_30d
    FROM customer_facts cf
    LEFT JOIN usage_30d u USING (customer_id)
    WHERE NOT cf.is_churned
)
SELECT customer_id, plan, company_size, region, acquisition_channel, current_mrr,
       adopted_core_d14, events_last_30d, events_prior_30d,
       CASE
         WHEN NOT adopted_core_d14 AND events_last_30d < events_prior_30d THEN 'High'
         WHEN NOT adopted_core_d14 OR events_last_30d = 0                 THEN 'Medium'
         ELSE 'Low'
       END AS risk_tier,
       NTILE(4) OVER (ORDER BY current_mrr DESC, customer_id) AS mrr_quartile   -- 1 = highest-value accounts
FROM active
ORDER BY risk_tier, current_mrr DESC, customer_id;
