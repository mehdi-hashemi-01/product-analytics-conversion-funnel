-- Run once per user partition, after 09_cart_recovery.sql.
-- Count an ordered path if ANY cart lies between a view and a purchase.
CREATE OR REPLACE TEMP TABLE activity AS
SELECT user_id, user_session, product_id,
       MIN(event_time) FILTER (WHERE event_type = 'view') AS first_view,
       SUM(CASE WHEN event_type = 'view' THEN event_multiplicity ELSE 0 END)::BIGINT AS views,
       SUM(CASE WHEN event_type = 'cart' THEN event_multiplicity ELSE 0 END)::BIGINT AS adds,
       SUM(CASE WHEN event_type = 'remove_from_cart' THEN event_multiplicity ELSE 0 END)::BIGINT AS removals,
       SUM(CASE WHEN event_type = 'purchase' THEN event_multiplicity ELSE 0 END)::BIGINT AS purchases,
       SUM(CASE WHEN event_type = 'purchase' AND purchase_value_eligible
                THEN event_multiplicity ELSE 0 END)::BIGINT AS valued,
       SUM(CASE WHEN event_type = 'purchase' AND purchase_value_eligible
                THEN price * event_multiplicity ELSE 0 END) AS amount
FROM eligible_events
GROUP BY user_id, user_session, product_id;

CREATE OR REPLACE TEMP TABLE ordered_carts AS
SELECT a.user_id, a.user_session, a.product_id, MIN(e.event_time) AS ordered_cart
FROM activity a JOIN eligible_events e USING (user_id, user_session, product_id)
WHERE e.event_type = 'cart' AND e.event_time > a.first_view
GROUP BY a.user_id, a.user_session, a.product_id;

-- Reuse stage 09's censoring, removal and strict first-purchase rules.
CREATE OR REPLACE TEMP TABLE detail AS
SELECT p.product_id, p.user_id, strftime(p.first_event, '%Y-%m') AS unit_month,
       p.raw_events, p.distinct_records, a.views, a.adds, a.removals, a.purchases, a.valued, a.amount,
       o.ordered_cart IS NOT NULL AS ordered_add,
       COALESCE(o.ordered_cart < p.last_purchase, FALSE) AS ordered_buy,
       c.same_session_complete AS completed,
       c.removal_before_completion AS removed,
       NOT c.same_session_complete AS candidate,
       c.observed_recovery AS matched,
       NOT c.same_session_complete AND c.followup_seconds >= 604800 AS full_week,
       c.observed_recovery AND c.recovery_seconds <= 604800 AS matched_week
FROM product_units p
JOIN activity a USING (user_id, user_session, product_id)
LEFT JOIN ordered_carts o USING (user_id, user_session, product_id)
LEFT JOIN cart_results c USING (user_id, user_session, product_id);

DROP TABLE activity;
DROP TABLE ordered_carts;
DROP TABLE cart_results;
DROP TABLE session_units;
DROP TABLE product_units;

-- All sessions of one user reside in a single bucket. Distinct users can
-- therefore be summed across buckets for a given product and period.
CREATE OR REPLACE TEMP TABLE product_part AS
SELECT product_id, COALESCE(unit_month, 'Overall') AS period,
       COUNT(*) AS eligible_units,
       SUM(raw_events)::BIGINT AS raw_events,
       SUM(distinct_records)::BIGINT AS distinct_records,
       SUM(views)::BIGINT AS total_views,
       SUM(adds)::BIGINT AS cart_additions,
       SUM(removals)::BIGINT AS removal_events,
       SUM(purchases)::BIGINT AS purchase_events,
       SUM(valued)::BIGINT AS valued_purchase_events,
       SUM(amount) AS recorded_purchase_value,
       COUNT(DISTINCT user_id) FILTER (WHERE views > 0) AS unique_viewers,
       COUNT(DISTINCT user_id) FILTER (WHERE purchases > 0) AS unique_buyers,
       COUNT(*) FILTER (WHERE views > 0) AS view_units,
       COUNT(*) FILTER (WHERE adds > 0) AS cart_units,
       COUNT(*) FILTER (WHERE removals > 0) AS remove_units,
       COUNT(*) FILTER (WHERE purchases > 0) AS purchase_units,
       COUNT(*) FILTER (WHERE ordered_add) AS strict_cart_units,
       COUNT(*) FILTER (WHERE ordered_buy) AS strict_full_units,
       COUNT(*) FILTER (WHERE completed) AS strict_cart_purchase,
       COUNT(*) FILTER (WHERE removed) AS removal_units,
       COUNT(*) FILTER (WHERE candidate) AS candidate_units,
       COUNT(*) FILTER (WHERE matched) AS observed_recovered_units,
       COUNT(*) FILTER (WHERE full_week) AS complete_7d_followup_units,
       COUNT(*) FILTER (WHERE full_week AND matched_week) AS recovered_7d_units
FROM detail
GROUP BY GROUPING SETS ((product_id, unit_month), (product_id));

DROP TABLE detail;
DROP TABLE eligible_events;
