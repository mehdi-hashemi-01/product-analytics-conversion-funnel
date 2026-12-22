-- Stage 09 | Cart abandonment and recovery proxies.
-- Run on one user-hash partition. All timestamps are UTC.
-- eligible_events: valid user-session-product events from stage 03.
-- coverage_days: consecutive observed UTC date blocks and their last timestamp.

CREATE OR REPLACE TEMP TABLE session_units AS
SELECT user_id, user_session,
    MIN(event_time) AS first_event,
    MAX(event_time) AS session_end,
    MIN(event_time) FILTER (WHERE event_type = 'cart') AS first_cart,
    MAX(event_time) FILTER (WHERE event_type = 'purchase') AS last_purchase,
    BOOL_OR(event_type = 'view') AS has_view,
    BOOL_OR(event_type = 'remove_from_cart') AS has_remove,
    SUM(event_multiplicity)::BIGINT AS raw_events,
    COUNT(*) AS distinct_records
FROM eligible_events
GROUP BY user_id, user_session;

CREATE OR REPLACE TEMP TABLE product_units AS
SELECT user_id, user_session, product_id,
    MIN(event_time) AS first_event,
    MIN(event_time) FILTER (WHERE event_type = 'cart') AS first_cart,
    MAX(event_time) FILTER (WHERE event_type = 'purchase') AS last_purchase,
    BOOL_OR(event_type = 'view') AS has_view,
    BOOL_OR(event_type = 'remove_from_cart') AS has_remove,
    SUM(event_multiplicity)::BIGINT AS raw_events,
    COUNT(*) AS distinct_records
FROM eligible_events
GROUP BY user_id, user_session, product_id;

-- One anchor per carted session-product; repeated cart events do not
-- inflate the denominator. Match the first strictly subsequent purchase.
CREATE OR REPLACE TEMP TABLE cart_matches AS
SELECT a.user_id, a.user_session, a.product_id,
    MIN(e.event_time) FILTER (WHERE e.event_type = 'purchase') AS first_later_purchase,
    MIN(e.event_time) FILTER (WHERE e.event_type = 'remove_from_cart') AS first_later_removal
FROM product_units a
JOIN eligible_events e
    ON a.user_id = e.user_id AND a.user_session = e.user_session
    AND a.product_id = e.product_id AND e.event_time > a.first_cart
WHERE a.first_cart IS NOT NULL AND e.event_type IN ('purchase', 'remove_from_cart')
GROUP BY a.user_id, a.user_session, a.product_id;

CREATE OR REPLACE TEMP TABLE cart_anchors AS
SELECT p.user_id, p.user_session, p.product_id, p.first_cart,
    DATE_TRUNC('month', p.first_cart)::DATE AS cart_month,
    s.session_end, c.coverage_end,
    p.last_purchase IS NOT NULL AS purchase_present,
    COALESCE(p.last_purchase = p.first_cart, FALSE) AS tie_only,
    COALESCE(p.last_purchase < p.first_cart, FALSE) AS prior_only,
    m.first_later_purchase, m.first_later_removal,
    m.first_later_purchase IS NOT NULL AS same_session_complete,
    m.first_later_removal IS NOT NULL
      AND (m.first_later_purchase IS NULL OR m.first_later_removal < m.first_later_purchase)
      AS removal_before_completion,
    COALESCE(p.last_purchase > p.first_cart, FALSE) AS expected_same_session_complete
FROM product_units p
JOIN session_units s USING (user_id, user_session)
LEFT JOIN cart_matches m USING (user_id, user_session, product_id)
LEFT JOIN coverage_days c ON s.session_end::DATE = c.event_date
WHERE p.first_cart IS NOT NULL;

DROP TABLE cart_matches;

-- The closest purchase strictly after the complete observed session end.
-- Such a purchase necessarily has a different valid session key: a later
-- event in the original session would have extended its observed end.
-- It can match several earlier cart anchors; this is not sales attribution.
CREATE OR REPLACE TEMP TABLE later_purchase_times AS
SELECT DISTINCT user_id, product_id, event_time AS purchase_time
FROM eligible_events
WHERE event_type = 'purchase';

CREATE OR REPLACE TEMP TABLE next_purchases AS
SELECT a.user_id, a.user_session, a.product_id, p.purchase_time AS next_purchase
FROM (SELECT * FROM cart_anchors WHERE NOT same_session_complete) a
ASOF LEFT JOIN later_purchase_times p
    ON a.user_id = p.user_id AND a.product_id = p.product_id
    AND a.session_end < p.purchase_time;

CREATE OR REPLACE TEMP TABLE cart_results AS
SELECT a.*, n.next_purchase,
    n.next_purchase IS NOT NULL AND n.next_purchase <= a.coverage_end
      AS observed_recovery,
    n.next_purchase IS NOT NULL AND n.next_purchase > a.coverage_end
      AS purchase_after_coverage_gap,
    EPOCH(a.first_later_purchase - a.first_cart) AS same_session_seconds,
    CASE WHEN n.next_purchase <= a.coverage_end
         THEN EPOCH(n.next_purchase - a.session_end) END AS recovery_seconds,
    EPOCH(a.coverage_end - a.session_end) AS followup_seconds
FROM cart_anchors a
LEFT JOIN next_purchases n USING (user_id, user_session, product_id);

DROP TABLE next_purchases;
DROP TABLE later_purchase_times;
DROP TABLE cart_anchors;
