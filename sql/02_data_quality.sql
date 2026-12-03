-- Run from the project root. The Python script also accepts extracted CSV files.
SET TimeZone = 'UTC';

CREATE OR REPLACE TEMP TABLE quality_raw AS
SELECT
    event_time, event_type, product_id, category_id, category_code,
    brand, price, user_id, user_session,
    regexp_extract(filename, '([^/]+)$', 1) AS source_file
FROM read_csv(
    'dataset/*.csv.gz',
    header = true,
    all_varchar = true,
    filename = true
);

CREATE OR REPLACE TEMP VIEW quality_flags AS
WITH parsed AS (
    SELECT *,
        TRY_CAST(event_time AS TIMESTAMPTZ) AS parsed_time,
        TRY_CAST(price AS DOUBLE) AS parsed_price,
        TRY_STRPTIME(
            regexp_extract(source_file, '^([0-9]{4}-[A-Za-z]{3})', 1),
            '%Y-%b'
        )::DATE AS expected_month
    FROM quality_raw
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
        COALESCE(isfinite(parsed_time), FALSE) AND expected_month IS NOT NULL
            AND DATE_TRUNC('month', parsed_time)::DATE <> expected_month AS outside_file_month,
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
)
SELECT *,
    (
        missing_time OR invalid_time OR missing_event_type OR unexpected_event_type
        OR missing_product OR invalid_product_id OR missing_user OR invalid_user_id
        OR missing_session OR session_outer_whitespace
    ) AS core_review
FROM flags;

-- Count each issue separately; a row can appear in more than one check.
CREATE OR REPLACE TEMP TABLE quality_summary AS
SELECT
    COALESCE(source_file, 'ALL_FILES') AS source_file,
    COUNT(*) AS row_count,
    COUNT(*) FILTER (WHERE core_review) AS core_review_rows,
    COUNT(*) FILTER (WHERE missing_time) AS missing_time,
    COUNT(*) FILTER (WHERE missing_event_type) AS missing_event_type,
    COUNT(*) FILTER (WHERE missing_product) AS missing_product,
    COUNT(*) FILTER (WHERE missing_category) AS missing_category,
    COUNT(*) FILTER (WHERE missing_category_code) AS missing_category_code,
    COUNT(*) FILTER (WHERE missing_brand) AS missing_brand,
    COUNT(*) FILTER (WHERE missing_price) AS missing_price,
    COUNT(*) FILTER (WHERE missing_user) AS missing_user,
    COUNT(*) FILTER (WHERE missing_session) AS missing_session,
    COUNT(*) FILTER (WHERE invalid_time) AS invalid_time,
    COUNT(*) FILTER (WHERE outside_file_month) AS outside_file_month,
    COUNT(*) FILTER (WHERE unexpected_event_type) AS unexpected_event_type,
    COUNT(*) FILTER (WHERE invalid_product_id) AS invalid_product_id,
    COUNT(*) FILTER (WHERE invalid_category_id) AS invalid_category_id,
    COUNT(*) FILTER (WHERE invalid_user_id) AS invalid_user_id,
    COUNT(*) FILTER (WHERE session_outer_whitespace) AS session_outer_whitespace,
    COUNT(*) FILTER (WHERE invalid_price) AS invalid_price,
    COUNT(*) FILTER (WHERE negative_price) AS negative_price,
    COUNT(*) FILTER (WHERE zero_price) AS zero_price
FROM quality_flags
GROUP BY GROUPING SETS ((source_file), ());

CREATE OR REPLACE TEMP TABLE quality_checks AS
SELECT
    s.source_file,
    v.check_name,
    v.check_group,
    v.review_type,
    s.row_count,
    v.affected_rows,
    ROUND(100.0 * v.affected_rows / NULLIF(s.row_count, 0), 6) AS affected_pct
FROM quality_summary s
CROSS JOIN LATERAL (
    VALUES
        ('missing_time', 'missing', 'core', s.missing_time),
        ('missing_event_type', 'missing', 'core', s.missing_event_type),
        ('missing_product', 'missing', 'core', s.missing_product),
        ('missing_category', 'missing', 'attribute', s.missing_category),
        ('missing_category_code', 'missing', 'attribute', s.missing_category_code),
        ('missing_brand', 'missing', 'attribute', s.missing_brand),
        ('missing_price', 'missing', 'price', s.missing_price),
        ('missing_user', 'missing', 'core', s.missing_user),
        ('missing_session', 'missing', 'core', s.missing_session),
        ('invalid_time', 'validity', 'core', s.invalid_time),
        ('outside_file_month', 'coverage', 'review', s.outside_file_month),
        ('unexpected_event_type', 'validity', 'core', s.unexpected_event_type),
        ('invalid_product_id', 'validity', 'core', s.invalid_product_id),
        ('invalid_category_id', 'validity', 'attribute', s.invalid_category_id),
        ('invalid_user_id', 'validity', 'core', s.invalid_user_id),
        ('session_outer_whitespace', 'validity', 'core', s.session_outer_whitespace),
        ('invalid_price', 'validity', 'price', s.invalid_price),
        ('negative_price', 'price', 'price', s.negative_price),
        ('zero_price', 'price', 'review', s.zero_price)
) v(check_name, check_group, review_type, affected_rows);

-- Extra rows count repeated copies beyond the first, not all affected rows.
CREATE OR REPLACE TEMP TABLE quality_duplicate_summary AS
WITH within_files AS (
    SELECT source_file, COUNT(*) AS copies
    FROM quality_raw
    GROUP BY source_file, event_time, event_type, product_id, category_id,
             category_code, brand, price, user_id, user_session
    HAVING COUNT(*) > 1
),
within_summary AS (
    SELECT source_file,
        COUNT(*) AS duplicate_groups,
        SUM(copies) AS rows_in_duplicate_groups,
        SUM(copies - 1) AS extra_rows,
        0 AS cross_file_groups
    FROM within_files
    GROUP BY source_file
),
all_groups AS (
    SELECT
        COUNT(*) AS copies,
        MIN(source_file) <> MAX(source_file) AS crosses_files
    FROM quality_raw
    GROUP BY event_time, event_type, product_id, category_id,
             category_code, brand, price, user_id, user_session
    HAVING COUNT(*) > 1
),
all_summary AS (
    SELECT 'ALL_FILES' AS source_file,
        COUNT(*) AS duplicate_groups,
        COALESCE(SUM(copies), 0) AS rows_in_duplicate_groups,
        COALESCE(SUM(copies - 1), 0) AS extra_rows,
        COUNT(*) FILTER (WHERE crosses_files) AS cross_file_groups
    FROM all_groups
),
duplicates AS (
    SELECT * FROM within_summary
    UNION ALL
    SELECT * FROM all_summary
)
SELECT
    s.source_file,
    s.row_count,
    COALESCE(d.duplicate_groups, 0)::BIGINT AS duplicate_groups,
    COALESCE(d.rows_in_duplicate_groups, 0)::BIGINT AS rows_in_duplicate_groups,
    COALESCE(d.extra_rows, 0)::BIGINT AS extra_rows,
    ROUND(100.0 * COALESCE(d.extra_rows, 0) / NULLIF(s.row_count, 0), 6) AS extra_row_pct,
    CASE WHEN s.source_file = 'ALL_FILES' THEN COALESCE(d.cross_file_groups, 0) END AS cross_file_groups
FROM quality_summary s
LEFT JOIN duplicates d USING (source_file);

-- A user-session pair is the session key used in this project.
CREATE OR REPLACE TEMP TABLE quality_sessions AS
SELECT
    user_id,
    user_session,
    MIN(source_file) <> MAX(source_file) AS crosses_files,
    COUNT(*) AS event_rows
FROM quality_raw
WHERE regexp_full_match(user_id, '[0-9]+')
  AND NULLIF(TRIM(user_session), '') IS NOT NULL
  AND user_session = TRIM(user_session)
GROUP BY user_id, user_session;

CREATE OR REPLACE TEMP TABLE quality_session_summary AS
WITH reused AS (
    SELECT user_session
    FROM quality_sessions
    GROUP BY user_session
    HAVING COUNT(*) > 1
),
ties AS (
    SELECT COUNT(*) AS event_rows,
        MIN(event_type) <> MAX(event_type) AS mixed_event_types
    FROM quality_flags
    WHERE NOT missing_user AND NOT invalid_user_id
      AND NOT missing_session AND NOT session_outer_whitespace
      AND COALESCE(isfinite(parsed_time), FALSE)
      AND event_type IN ('view', 'cart', 'remove_from_cart', 'purchase')
    GROUP BY user_id, user_session, parsed_time
    HAVING COUNT(*) > 1
)
SELECT
    (SELECT COUNT(*) FROM quality_sessions) AS valid_session_pairs,
    (SELECT COUNT(DISTINCT user_session) FROM quality_sessions) AS distinct_session_labels,
    (SELECT COUNT(*) FROM quality_sessions WHERE crosses_files) AS cross_file_session_pairs,
    (SELECT COUNT(*) FROM reused) AS session_labels_with_multiple_users,
    (SELECT COUNT(*) FROM ties) AS same_timestamp_groups,
    (SELECT COALESCE(SUM(event_rows), 0) FROM ties) AS rows_in_same_timestamp_groups,
    (SELECT COUNT(*) FROM ties WHERE mixed_event_types) AS mixed_event_type_tie_groups;

-- Small diagnostic sample, not the complete list of affected rows.
CREATE OR REPLACE TEMP TABLE quality_issue_examples AS
SELECT
    source_file, event_time, event_type, product_id, category_id,
    price, user_id, user_session,
    core_review, missing_time, invalid_time, outside_file_month,
    missing_event_type, unexpected_event_type, missing_product,
    invalid_product_id, missing_user, invalid_user_id, missing_session,
    session_outer_whitespace, missing_price, invalid_price, negative_price
FROM quality_flags
WHERE core_review OR outside_file_month OR invalid_price OR negative_price OR missing_price
LIMIT 50;

-- Results are also available directly in a DuckDB SQL client.
SELECT source_file, row_count, core_review_rows,
    ROUND(100.0 * core_review_rows / NULLIF(row_count, 0), 6) AS core_review_pct
FROM quality_summary
ORDER BY source_file;

SELECT * FROM quality_checks ORDER BY source_file, check_group, check_name;
SELECT * FROM quality_duplicate_summary ORDER BY source_file;
SELECT * FROM quality_session_summary;
SELECT * FROM quality_issue_examples;
