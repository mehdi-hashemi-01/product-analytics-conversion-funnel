-- Run from the repository root, after stages 03 and 04.
-- User KPIs use UTC event dates; session KPIs use first observed session month.
SET TimeZone = 'UTC';

CREATE OR REPLACE TEMP VIEW eligible_events AS
SELECT
    event_time::DATE AS event_date,
    DATE_TRUNC('month', event_time)::DATE AS event_month,
    user_id,
    event_type,
    event_multiplicity,
    session_event_eligible,
    purchase_value_eligible,
    price
FROM read_parquet('dataset/processed/events.parquet')
WHERE user_event_eligible;

CREATE OR REPLACE TEMP VIEW daily_user_kpis AS
SELECT
    event_date,
    COUNT(DISTINCT user_id) AS active_users,
    COUNT(DISTINCT user_id) FILTER (WHERE event_type = 'purchase') AS buyers,
    SUM(event_multiplicity)::BIGINT AS raw_events,
    COUNT(*) AS distinct_records,
    COALESCE(SUM(event_multiplicity) FILTER (WHERE event_type = 'purchase'), 0)::BIGINT
        AS raw_purchase_events,
    COUNT(*) FILTER (WHERE event_type = 'purchase') AS distinct_purchase_records,
    COALESCE(SUM(event_multiplicity) FILTER (WHERE purchase_value_eligible), 0)::BIGINT
        AS value_eligible_raw_purchase_events,
    COUNT(*) FILTER (WHERE purchase_value_eligible) AS value_eligible_distinct_purchase_records,
    COALESCE(SUM(price * event_multiplicity) FILTER (WHERE purchase_value_eligible), 0.0)
        AS raw_purchase_event_value,
    COALESCE(SUM(price) FILTER (WHERE purchase_value_eligible), 0.0)
        AS distinct_purchase_record_value,
    COALESCE(SUM(event_multiplicity) FILTER (WHERE session_event_eligible), 0)::BIGINT
        AS session_eligible_raw_events,
    COUNT(*) FILTER (WHERE session_event_eligible) AS session_eligible_distinct_records
FROM eligible_events
GROUP BY event_date;

-- Count unique users independently per month and across the full period.
CREATE OR REPLACE TEMP VIEW user_month_and_total AS
SELECT
    event_month,
    COUNT(DISTINCT user_id) AS active_users,
    COUNT(DISTINCT user_id) FILTER (WHERE event_type = 'purchase') AS buyers
FROM eligible_events
GROUP BY GROUPING SETS ((event_month), ());

-- Reconcile session-eligible purchases independently against the session table.
CREATE OR REPLACE TEMP VIEW session_event_bridge AS
SELECT
    SUM(event_multiplicity)::BIGINT AS raw_events,
    COUNT(*) AS distinct_records,
    COALESCE(SUM(event_multiplicity) FILTER (WHERE event_type = 'purchase'), 0)::BIGINT
        AS raw_purchase_events,
    COUNT(*) FILTER (WHERE event_type = 'purchase') AS distinct_purchase_records,
    COALESCE(SUM(event_multiplicity) FILTER (WHERE purchase_value_eligible), 0)::BIGINT
        AS value_eligible_raw_purchase_events,
    COUNT(*) FILTER (WHERE purchase_value_eligible) AS value_eligible_distinct_purchase_records,
    COALESCE(SUM(price * event_multiplicity) FILTER (WHERE purchase_value_eligible), 0.0)
        AS raw_purchase_event_value,
    COALESCE(SUM(price) FILTER (WHERE purchase_value_eligible), 0.0)
        AS distinct_purchase_record_value,
    COUNT(DISTINCT user_id) AS distinct_users
FROM eligible_events
WHERE session_event_eligible;

CREATE OR REPLACE TEMP VIEW session_month_and_total AS
SELECT
    session_month,
    COUNT(*) AS sessions,
    COUNT(DISTINCT user_id) AS distinct_users,
    COUNT(*) FILTER (WHERE has_purchase) AS purchase_sessions,
    SUM(raw_events)::BIGINT AS raw_events,
    SUM(distinct_records)::BIGINT AS distinct_records,
    SUM(raw_purchase_events)::BIGINT AS raw_purchase_events,
    SUM(distinct_purchase_records)::BIGINT AS distinct_purchase_records,
    SUM(value_eligible_raw_purchase_events)::BIGINT AS value_eligible_raw_purchase_events,
    SUM(value_eligible_distinct_purchase_records)::BIGINT AS value_eligible_distinct_purchase_records,
    SUM(raw_purchase_event_value) AS raw_purchase_event_value,
    SUM(distinct_purchase_record_value) AS distinct_purchase_record_value
FROM read_parquet('dataset/processed/sessions.parquet')
GROUP BY GROUPING SETS ((session_month), ());
