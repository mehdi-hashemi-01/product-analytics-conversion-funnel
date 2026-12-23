-- Static product attributes across all eligible events. Retain missingness for auditing.
WITH src AS (
 SELECT CAST(product_id AS VARCHAR) product_id,
        nullif(trim(CAST(category_id AS VARCHAR)), '') cat,
        nullif(lower(trim(CAST(brand AS VARCHAR))), '') b,
        event_multiplicity n
 FROM read_parquet(?) WHERE session_event_eligible
), normalized AS (
 SELECT product_id, cat, nullif(b, 'unknown') brand_key, n FROM src
)
SELECT product_id, count(distinct cat) category_count,
       CASE count(distinct cat) WHEN 0 THEN '[missing]' WHEN 1 THEN min(cat)
            ELSE '[conflict]' END category,
       count(distinct brand_key) brand_count,
       CASE count(distinct brand_key) WHEN 0 THEN '[missing]' WHEN 1 THEN min(brand_key)
            ELSE '[conflict]' END brand,
       sum(n)::BIGINT source_events,
       sum(CASE WHEN brand_key IS NULL THEN n ELSE 0 END)::BIGINT missing_brand_events
FROM normalized GROUP BY product_id
