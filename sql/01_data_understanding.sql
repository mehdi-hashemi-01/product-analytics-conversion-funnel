-- Run from the project root using DuckDB.
-- This version reads the original .csv.gz files.
SET TimeZone = 'UTC';

CREATE OR REPLACE TEMP VIEW events AS
SELECT *
FROM read_csv(
    'dataset/*.csv.gz',
    header = true,
    all_varchar = true,
    filename = true
);

SELECT * FROM events LIMIT 10;

DESCRIBE events;

SELECT
    filename,
    COUNT(*) AS event_rows,
    COUNT(DISTINCT user_id) AS unique_users,
    COUNT(DISTINCT (user_id, user_session))
        FILTER (WHERE user_id IS NOT NULL AND user_session IS NOT NULL) AS unique_sessions,
    COUNT(DISTINCT product_id) AS unique_products,
    MIN(TRY_CAST(event_time AS TIMESTAMPTZ)) AS first_event,
    MAX(TRY_CAST(event_time AS TIMESTAMPTZ)) AS last_event
FROM events
GROUP BY filename
ORDER BY filename;

SELECT
    event_type,
    COUNT(*) AS event_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 4) AS event_pct
FROM events
GROUP BY event_type
ORDER BY event_count DESC;

SELECT
    filename,
    COUNT(*) FILTER (WHERE event_time IS NULL) AS missing_event_time,
    COUNT(*) FILTER (WHERE event_type IS NULL) AS missing_event_type,
    COUNT(*) FILTER (WHERE user_id IS NULL) AS missing_user_id,
    COUNT(*) FILTER (WHERE user_session IS NULL) AS missing_session,
    COUNT(*) FILTER (WHERE product_id IS NULL) AS missing_product,
    COUNT(*) FILTER (WHERE category_id IS NULL) AS missing_category_id,
    COUNT(*) FILTER (WHERE category_code IS NULL) AS missing_category_code,
    COUNT(*) FILTER (WHERE brand IS NULL) AS missing_brand,
    COUNT(*) FILTER (WHERE price IS NULL) AS missing_price
FROM events
GROUP BY filename
ORDER BY filename;

SELECT
    COUNT(*) AS total_events,
    COUNT(DISTINCT user_id) AS unique_users,
    COUNT(DISTINCT (user_id, user_session))
        FILTER (WHERE user_id IS NOT NULL AND user_session IS NOT NULL) AS unique_sessions,
    COUNT(DISTINCT product_id) AS unique_products
FROM events;
