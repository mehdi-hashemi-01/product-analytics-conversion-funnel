-- A session is one valid (user_id, user_session) pair across all source files.
SET TimeZone = 'UTC';

CREATE OR REPLACE TEMP VIEW events AS
SELECT * FROM read_parquet('dataset/processed/events.parquet');

CREATE OR REPLACE TEMP VIEW session_features AS
WITH session_groups AS (
    SELECT
        user_id,
        user_session,
        MIN(event_time) AS first_event_time,
        MAX(event_time) AS last_event_time,
        COUNT(DISTINCT source_file) AS source_file_count,
        SUM(event_multiplicity)::BIGINT AS raw_events,
        COUNT(*) AS distinct_records,
        COUNT(DISTINCT product_id) AS distinct_products,
        SUM(event_multiplicity) FILTER (WHERE event_type = 'view')::BIGINT AS raw_view_events,
        SUM(event_multiplicity) FILTER (WHERE event_type = 'cart')::BIGINT AS raw_cart_events,
        SUM(event_multiplicity) FILTER (WHERE event_type = 'remove_from_cart')::BIGINT AS raw_remove_events,
        SUM(event_multiplicity) FILTER (WHERE event_type = 'purchase')::BIGINT AS raw_purchase_events,
        COUNT(*) FILTER (WHERE event_type = 'view') AS distinct_view_records,
        COUNT(*) FILTER (WHERE event_type = 'cart') AS distinct_cart_records,
        COUNT(*) FILTER (WHERE event_type = 'remove_from_cart') AS distinct_remove_records,
        COUNT(*) FILTER (WHERE event_type = 'purchase') AS distinct_purchase_records,
        COUNT(DISTINCT product_id) FILTER (WHERE event_type = 'view') AS viewed_products,
        COUNT(DISTINCT product_id) FILTER (WHERE event_type = 'cart') AS carted_products,
        COUNT(DISTINCT product_id) FILTER (WHERE event_type = 'purchase') AS purchased_products,
        MIN(event_time) FILTER (WHERE event_type = 'view') AS first_view_time,
        MIN(event_time) FILTER (WHERE event_type = 'cart') AS first_cart_time,
        MIN(event_time) FILTER (WHERE event_type = 'remove_from_cart') AS first_remove_time,
        MIN(event_time) FILTER (WHERE event_type = 'purchase') AS first_purchase_time,
        COALESCE(SUM(event_multiplicity) FILTER (WHERE price_eligible), 0)::BIGINT
            AS price_eligible_raw_events,
        COALESCE(SUM(event_multiplicity) FILTER (WHERE zero_price), 0)::BIGINT
            AS zero_price_raw_events,
        COALESCE(SUM(event_multiplicity) FILTER (WHERE negative_price), 0)::BIGINT
            AS negative_price_raw_events,
        COALESCE(SUM(event_multiplicity) FILTER (WHERE purchase_value_eligible), 0)::BIGINT
            AS value_eligible_raw_purchase_events,
        COUNT(*) FILTER (WHERE purchase_value_eligible) AS value_eligible_distinct_purchase_records,
        COALESCE(SUM(price * event_multiplicity) FILTER (WHERE purchase_value_eligible), 0.0)
            AS raw_purchase_event_value,
        COALESCE(SUM(price) FILTER (WHERE purchase_value_eligible), 0.0)
            AS distinct_purchase_record_value
    FROM events
    WHERE session_event_eligible
    GROUP BY user_id, user_session
)
SELECT
    user_id,
    user_session,
    user_id || ':' || user_session AS session_key,
    first_event_time,
    last_event_time,
    first_event_time::DATE AS session_date,
    DATE_TRUNC('month', first_event_time)::DATE AS session_month,
    EXTRACT(HOUR FROM first_event_time)::UTINYINT AS session_hour,
    EXTRACT(ISODOW FROM first_event_time)::UTINYINT AS day_of_week,
    EXTRACT(ISODOW FROM first_event_time) IN (6, 7) AS is_weekend,
    EPOCH(last_event_time - first_event_time) AS duration_seconds,
    source_file_count,
    source_file_count > 1 AS spans_source_files,
    raw_events,
    distinct_records,
    raw_events - distinct_records AS extra_events,
    COALESCE(raw_view_events, 0)::BIGINT AS raw_view_events,
    COALESCE(raw_cart_events, 0)::BIGINT AS raw_cart_events,
    COALESCE(raw_remove_events, 0)::BIGINT AS raw_remove_events,
    COALESCE(raw_purchase_events, 0)::BIGINT AS raw_purchase_events,
    distinct_view_records,
    distinct_cart_records,
    distinct_remove_records,
    distinct_purchase_records,
    distinct_products,
    viewed_products,
    carted_products,
    purchased_products,
    first_view_time,
    first_cart_time,
    first_remove_time,
    first_purchase_time,
    distinct_view_records > 0 AS has_view,
    distinct_cart_records > 0 AS has_cart,
    distinct_remove_records > 0 AS has_remove,
    distinct_purchase_records > 0 AS has_purchase,
    distinct_cart_records > 0 AND distinct_purchase_records = 0 AS cart_without_purchase,
    price_eligible_raw_events,
    zero_price_raw_events,
    negative_price_raw_events,
    value_eligible_raw_purchase_events,
    value_eligible_distinct_purchase_records,
    raw_purchase_event_value,
    distinct_purchase_record_value
FROM session_groups;

-- Run these queries in a DuckDB client for a quick inspection.
DESCRIBE session_features;
SELECT * FROM session_features LIMIT 10;
