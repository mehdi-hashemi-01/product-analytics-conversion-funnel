-- Run from the repository root after stages 03 and 04.
SET TimeZone = 'UTC';

CREATE OR REPLACE TEMP VIEW events AS
SELECT source_file, event_date, event_hour, day_of_week, event_type,
       user_id, event_multiplicity, user_event_eligible, session_event_eligible
FROM read_parquet('dataset/processed/events.parquet');

CREATE OR REPLACE TEMP VIEW eligible_events AS
SELECT * FROM events WHERE user_event_eligible;

CREATE OR REPLACE TEMP VIEW sessions AS
SELECT * FROM read_parquet('dataset/processed/sessions.parquet');

-- Keep source totals separate from the eligible behavioral population.
CREATE OR REPLACE TEMP VIEW source_counts AS
SELECT source_file, event_type,
       SUM(event_multiplicity)::BIGINT AS raw_events,
       COUNT(*) AS distinct_records,
       COALESCE(SUM(event_multiplicity) FILTER (WHERE user_event_eligible), 0)::BIGINT AS eligible_raw_events,
       COUNT(*) FILTER (WHERE user_event_eligible) AS eligible_distinct_records,
       COALESCE(SUM(event_multiplicity) FILTER (WHERE session_event_eligible), 0)::BIGINT AS session_eligible_raw_events,
       COUNT(*) FILTER (WHERE session_event_eligible) AS session_eligible_distinct_records
FROM events GROUP BY source_file, event_type;

CREATE OR REPLACE TEMP VIEW event_reach AS
SELECT event_type, COUNT(DISTINCT user_id) AS event_users,
       SUM(event_multiplicity)::BIGINT AS raw_events,
       COUNT(*) AS distinct_records
FROM eligible_events GROUP BY event_type;

CREATE OR REPLACE TEMP VIEW daily_activity AS
SELECT event_date, event_type, SUM(event_multiplicity)::BIGINT AS raw_events,
       COUNT(*) AS distinct_records
FROM eligible_events GROUP BY event_date, event_type;

CREATE OR REPLACE TEMP VIEW hourly_activity AS
SELECT day_of_week, event_hour, event_type,
       SUM(event_multiplicity)::BIGINT AS raw_events, COUNT(*) AS distinct_records
FROM eligible_events GROUP BY day_of_week, event_hour, event_type;

-- Session presence is independent of identical-record multiplicity.
CREATE OR REPLACE TEMP VIEW session_activity AS
SELECT has_purchase, COUNT(*) AS sessions,
       SUM(raw_view_events)::BIGINT AS raw_view_events,
       SUM(raw_cart_events)::BIGINT AS raw_cart_events,
       SUM(raw_remove_events)::BIGINT AS raw_remove_events,
       SUM(raw_purchase_events)::BIGINT AS raw_purchase_events,
       SUM(distinct_view_records)::BIGINT AS distinct_view_records,
       SUM(distinct_cart_records)::BIGINT AS distinct_cart_records,
       SUM(distinct_remove_records)::BIGINT AS distinct_remove_records,
       SUM(distinct_purchase_records)::BIGINT AS distinct_purchase_records,
       COUNT(*) FILTER (WHERE has_view) AS view_sessions,
       COUNT(*) FILTER (WHERE has_cart) AS cart_sessions,
       COUNT(*) FILTER (WHERE has_remove) AS remove_sessions,
       COUNT(*) FILTER (WHERE has_purchase) AS purchase_sessions
FROM sessions GROUP BY has_purchase;
