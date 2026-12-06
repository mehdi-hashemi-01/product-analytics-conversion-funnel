-- Stage 08 | Ordered conversion funnel (DuckDB).
-- Executed once per user-hash partition and grain by the Python runner.
-- The runner replaces {{keys}}, {{filter}}, {{month}}, {{join}}, {{qualified_keys}}.
-- eligible_events contains eligible prepared rows with UTC timestamps.
-- A full path exists iff at least one cart lies between the earliest view
-- and the latest purchase. This considers ALL carts, not just the first cart.
CREATE OR REPLACE TEMP TABLE unit_bounds AS
SELECT
    {{keys}},
    {{month}} AS unit_month,
    MIN(event_time) AS first_event_time,
    MAX(event_time) AS last_event_time,
    MIN(event_time) FILTER (WHERE event_type = 'view') AS first_view,
    MAX(event_time) FILTER (WHERE event_type = 'purchase') AS last_purchase,
    BOOL_OR(event_type = 'view') AS has_view,
    BOOL_OR(event_type = 'cart') AS has_cart,
    BOOL_OR(event_type = 'purchase') AS has_purchase,
    BOOL_OR(event_type = 'remove_from_cart') AS has_remove,
    SUM(event_multiplicity)::BIGINT AS raw_events,
    COUNT(*) AS distinct_records
FROM eligible_events
WHERE {{filter}}
GROUP BY {{keys}};

CREATE OR REPLACE TEMP TABLE cart_matches AS
SELECT
    {{qualified_keys}},
    BOOL_OR(e.event_time > b.first_view) AS strict_cart,
    BOOL_OR(e.event_time >= b.first_view) AS relaxed_cart,
    BOOL_OR(e.event_time > b.first_view AND e.event_time < b.last_purchase) AS strict_full,
    BOOL_OR(e.event_time >= b.first_view AND e.event_time <= b.last_purchase) AS relaxed_full
FROM eligible_events e
JOIN unit_bounds b ON {{join}}
WHERE e.event_type = 'cart' AND ({{filter}})
    AND b.has_view
GROUP BY {{qualified_keys}};

CREATE OR REPLACE TEMP TABLE ordered_units AS
SELECT
    b.* EXCLUDE (first_view, last_purchase),
    b.has_view AND b.has_cart AS presence_cart,
    b.has_view AND b.has_cart AND b.has_purchase AS presence_full,
    COALESCE(c.strict_cart, FALSE) AS strict_cart,
    COALESCE(c.relaxed_cart, FALSE) AS relaxed_cart,
    COALESCE(c.strict_full, FALSE) AS strict_full,
    COALESCE(c.relaxed_full, FALSE) AS relaxed_full
FROM unit_bounds b
LEFT JOIN cart_matches c USING ({{keys}});
DROP TABLE unit_bounds;
DROP TABLE cart_matches;
