-- Run from the repository root. The Python runner partitions the event input.
SET TimeZone = 'UTC';

CREATE OR REPLACE TEMP VIEW events AS
SELECT user_id, user_session, product_id, event_month, event_type,
       event_multiplicity, user_event_eligible, session_event_eligible
FROM read_parquet('dataset/processed/events.parquet');

CREATE OR REPLACE TEMP VIEW sessions AS
SELECT * FROM read_parquet('dataset/processed/sessions.parquet');

CREATE OR REPLACE TEMP VIEW partition_events AS
SELECT * FROM events;

-- A mask represents event presence, not the order of actions.
CREATE OR REPLACE TEMP VIEW session_masks AS
SELECT 'Session' AS grain, SUBSTR(CAST(session_month AS VARCHAR), 1, 7) AS period,
       CASE WHEN has_view THEN 1 ELSE 0 END +
       CASE WHEN has_cart THEN 2 ELSE 0 END +
       CASE WHEN has_purchase THEN 4 ELSE 0 END +
       CASE WHEN has_remove THEN 8 ELSE 0 END AS mask,
       raw_events, distinct_records
FROM sessions;

CREATE OR REPLACE TEMP VIEW session_counts AS
SELECT grain, period, mask, COUNT(*) AS units,
       SUM(raw_events) AS raw_events, SUM(distinct_records) AS distinct_records
FROM session_masks GROUP BY grain, period, mask
UNION ALL
SELECT grain, 'Overall', mask, COUNT(*), SUM(raw_events), SUM(distinct_records)
FROM session_masks GROUP BY grain, mask;

CREATE OR REPLACE TEMP VIEW user_masks AS
SELECT 'User' AS grain, 'Overall' AS period,
       MAX(CASE WHEN event_type = 'view' THEN 1 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'cart' THEN 2 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'purchase' THEN 4 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'remove_from_cart' THEN 8 ELSE 0 END) AS mask,
       SUM(event_multiplicity) AS raw_events, COUNT(*) AS distinct_records
FROM partition_events WHERE user_event_eligible
GROUP BY user_id
UNION ALL
SELECT 'User', SUBSTR(CAST(event_month AS VARCHAR), 1, 7),
       MAX(CASE WHEN event_type = 'view' THEN 1 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'cart' THEN 2 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'purchase' THEN 4 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'remove_from_cart' THEN 8 ELSE 0 END),
       SUM(event_multiplicity), COUNT(*)
FROM partition_events WHERE user_event_eligible
GROUP BY user_id, event_month;

CREATE OR REPLACE TEMP VIEW user_counts AS
SELECT grain, period, mask, COUNT(*) AS units,
       SUM(raw_events) AS raw_events, SUM(distinct_records) AS distinct_records
FROM user_masks GROUP BY grain, period, mask;

-- All events for a session-product pair are kept together across source files.
CREATE OR REPLACE TEMP VIEW product_masks AS
SELECT 'Session-Product' AS grain,
       SUBSTR(CAST(MIN(event_month) AS VARCHAR), 1, 7) AS period,
       MAX(CASE WHEN event_type = 'view' THEN 1 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'cart' THEN 2 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'purchase' THEN 4 ELSE 0 END) +
       MAX(CASE WHEN event_type = 'remove_from_cart' THEN 8 ELSE 0 END) AS mask,
       SUM(event_multiplicity) AS raw_events, COUNT(*) AS distinct_records
FROM partition_events WHERE session_event_eligible
GROUP BY user_id, user_session, product_id;

CREATE OR REPLACE TEMP VIEW product_counts AS
SELECT grain, period, mask, COUNT(*) AS units,
       SUM(raw_events) AS raw_events, SUM(distinct_records) AS distinct_records
FROM product_masks GROUP BY grain, period, mask;

-- Query session_counts, user_counts and product_counts after setting the input.
-- The Python runner combines partitions and builds the reporting tables.
