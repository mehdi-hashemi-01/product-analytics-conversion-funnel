-- Only user-eligible purchase events enter the buyer history.
CREATE TEMP TABLE purchase_days AS
SELECT user_id, CAST(event_date AS DATE) AS purchase_date,
       CAST(SUM(event_multiplicity) AS BIGINT) AS purchase_events,
       COUNT(*) AS purchase_records,
       CAST(SUM(CASE WHEN purchase_value_eligible THEN event_multiplicity ELSE 0 END) AS BIGINT) AS priced_events,
       COUNT(*) FILTER (WHERE purchase_value_eligible) AS priced_records,
       SUM(CASE WHEN purchase_value_eligible THEN CAST(price AS DOUBLE) * event_multiplicity ELSE 0.0 END) AS recorded_value,
       SUM(CASE WHEN purchase_value_eligible THEN CAST(price AS DOUBLE) ELSE 0.0 END) AS distinct_value
FROM source_events
WHERE user_event_eligible AND event_type = 'purchase'
GROUP BY user_id, CAST(event_date AS DATE);

CREATE TEMP TABLE historical_buyers AS
SELECT user_id, MIN(purchase_date) AS first_purchase_date,
       MAX(purchase_date) AS last_purchase_date,
       COUNT(*) AS purchase_days,
       CAST(SUM(purchase_events) AS BIGINT) AS purchase_events,
       CAST(SUM(purchase_records) AS BIGINT) AS purchase_records,
       CAST(SUM(priced_events) AS BIGINT) AS priced_events,
       CAST(SUM(priced_records) AS BIGINT) AS priced_records,
       SUM(recorded_value) AS recorded_value,
       SUM(distinct_value) AS distinct_value
FROM purchase_days GROUP BY user_id;

-- Trailing 60 calendar days, strictly before each cutoff.
CREATE TEMP TABLE snapshot_profiles AS
SELECT c.cutoff, c.role, d.user_id,
       DATE_DIFF('day', MAX(d.purchase_date), c.cutoff) AS recency_days,
       COUNT(*) AS purchase_days,
       CAST(SUM(d.purchase_events) AS BIGINT) AS purchase_events,
       CAST(SUM(d.priced_events) AS BIGINT) AS priced_events,
       SUM(d.recorded_value) AS recorded_value
FROM purchase_days d
JOIN cutoffs c ON d.purchase_date >= c.cutoff - INTERVAL 60 DAY
              AND d.purchase_date < c.cutoff
GROUP BY c.cutoff, c.role, d.user_id;

-- The score cutoff has no observed outcome. Do not turn unavailable labels into zero.
CREATE TEMP TABLE snapshot_outcomes AS
SELECT s.cutoff, s.user_id, COUNT(d.purchase_date) AS future_purchase_days,
       CAST(COALESCE(SUM(d.purchase_events), 0) AS BIGINT) AS future_purchase_events,
       CAST(COALESCE(SUM(d.priced_events), 0) AS BIGINT) AS future_priced_events,
       COALESCE(SUM(d.recorded_value), 0.0) AS future_value
FROM snapshot_profiles s
LEFT JOIN purchase_days d ON s.user_id = d.user_id
      AND d.purchase_date >= s.cutoff
      AND d.purchase_date < s.cutoff + INTERVAL 28 DAY
WHERE s.role <> 'score'
GROUP BY s.cutoff, s.user_id;
