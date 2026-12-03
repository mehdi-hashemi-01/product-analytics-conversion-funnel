-- The Python runner supplies the monthly file paths and exports Parquet.
SET TimeZone = 'UTC';

-- Compare the original field values before parsing or filling attributes.
CREATE OR REPLACE TEMP TABLE event_groups AS
SELECT
    event_time, event_type, product_id, category_id, category_code,
    brand, price, user_id, user_session,
    regexp_extract(filename, '([^/]+)$', 1) AS source_file,
    COUNT(*)::BIGINT AS event_multiplicity
FROM read_csv(
    'dataset/*.csv.gz',
    header = true,
    all_varchar = true,
    filename = true
)
GROUP BY ALL;

CREATE OR REPLACE TEMP VIEW prepared_events AS
WITH parsed AS (
    SELECT *,
        TRY_CAST(event_time AS TIMESTAMPTZ) AS parsed_time,
        TRY_CAST(price AS DOUBLE) AS parsed_price,
        TRY_STRPTIME(
            regexp_extract(source_file, '^([0-9]{4}-[A-Za-z]{3})', 1),
            '%Y-%b'
        )::DATE AS source_month
    FROM event_groups
),
flags AS (
    SELECT *,
        NULLIF(TRIM(event_time), '') IS NULL AS missing_time,
        NULLIF(TRIM(event_type), '') IS NULL AS missing_event_type,
        NULLIF(TRIM(product_id), '') IS NULL AS missing_product,
        NULLIF(TRIM(category_id), '') IS NULL AS missing_category,
        NULLIF(TRIM(category_code), '') IS NULL AS missing_category_code,
        NULLIF(TRIM(brand), '') IS NULL AS missing_brand,
        NULLIF(TRIM(price), '') IS NULL AS missing_price,
        NULLIF(TRIM(user_id), '') IS NULL AS missing_user,
        NULLIF(TRIM(user_session), '') IS NULL AS missing_session,
        NOT missing_time
            AND (parsed_time IS NULL OR NOT isfinite(parsed_time)) AS invalid_time,
        COALESCE(isfinite(parsed_time), FALSE) AND source_month IS NOT NULL
            AND DATE_TRUNC('month', parsed_time)::DATE <> source_month AS outside_file_month,
        NOT missing_event_type
            AND event_type NOT IN ('view', 'cart', 'remove_from_cart', 'purchase') AS unexpected_event_type,
        NOT missing_product AND NOT regexp_full_match(product_id, '[0-9]+') AS invalid_product_id,
        NOT missing_category AND NOT regexp_full_match(category_id, '[0-9]+') AS invalid_category_id,
        NOT missing_user AND NOT regexp_full_match(user_id, '[0-9]+') AS invalid_user_id,
        NOT missing_session AND user_session <> TRIM(user_session) AS session_outer_whitespace,
        NOT missing_price
            AND (parsed_price IS NULL OR NOT isfinite(parsed_price)) AS invalid_price,
        COALESCE(isfinite(parsed_price) AND parsed_price < 0, FALSE) AS negative_price,
        COALESCE(isfinite(parsed_price) AND parsed_price = 0, FALSE) AS zero_price
    FROM parsed
),
eligible AS (
    SELECT *,
        CASE WHEN NOT missing_time AND NOT invalid_time THEN parsed_time END AS event_time_utc,
        CASE WHEN NOT missing_price AND NOT invalid_price THEN parsed_price END AS price_numeric,
        NOT (missing_user OR invalid_user_id OR missing_session OR session_outer_whitespace)
            AS session_key_valid,
        NOT (missing_time OR invalid_time OR missing_event_type OR unexpected_event_type
            OR missing_product OR invalid_product_id OR missing_user OR invalid_user_id)
            AS user_event_eligible,
        NOT (missing_price OR invalid_price OR negative_price) AS price_eligible
    FROM flags
)
SELECT
    source_file,
    source_month,
    event_time AS event_time_raw,
    event_time_utc AS event_time,
    event_time_utc::DATE AS event_date,
    DATE_TRUNC('month', event_time_utc)::DATE AS event_month,
    EXTRACT(HOUR FROM event_time_utc)::UTINYINT AS event_hour,
    EXTRACT(ISODOW FROM event_time_utc)::UTINYINT AS day_of_week,
    EXTRACT(ISODOW FROM event_time_utc) IN (6, 7) AS is_weekend,
    event_type,
    product_id,
    category_id,
    category_code,
    brand,
    CASE WHEN missing_brand THEN 'Unknown' ELSE brand END AS brand_group,
    price AS price_raw,
    price_numeric AS price,
    user_id,
    user_session,
    -- The numeric user ID and the separator make this key unambiguous.
    CASE WHEN session_key_valid THEN user_id || ':' || user_session END AS session_key,
    event_multiplicity,
    event_multiplicity > 1 AS is_repeated_group,
    session_key_valid,
    user_event_eligible,
    user_event_eligible AND session_key_valid AS session_event_eligible,
    price_eligible,
    COALESCE(user_event_eligible AND event_type = 'purchase' AND price_eligible, FALSE)
        AS purchase_value_eligible,
    NOT (user_event_eligible AND session_key_valid) AS core_review,
    missing_time,
    missing_event_type,
    missing_product,
    missing_category,
    missing_category_code,
    missing_brand,
    missing_price,
    missing_user,
    missing_session,
    invalid_time,
    outside_file_month,
    unexpected_event_type,
    invalid_product_id,
    invalid_category_id,
    invalid_user_id,
    session_outer_whitespace,
    invalid_price,
    negative_price,
    zero_price
FROM eligible;

-- Inspect the prepared schema or rows in a DuckDB client.
DESCRIBE prepared_events;
SELECT * FROM prepared_events LIMIT 10;
