-- All dates are UTC. Partitions contain complete observed user histories.
CREATE OR REPLACE TEMP TABLE daily AS
SELECT user_id,event_time::DATE AS day,
       sum(event_multiplicity)::BIGINT AS events,
       sum(CASE WHEN event_type='purchase' THEN event_multiplicity ELSE 0 END)::BIGINT AS purchase_events,
       sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
                THEN event_multiplicity ELSE 0 END)::BIGINT AS valued_events,
       sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
                THEN price*event_multiplicity ELSE 0 END) AS recorded_value
FROM part GROUP BY user_id,day;

CREATE OR REPLACE TEMP TABLE dates AS
SELECT *,min(day) OVER (PARTITION BY user_id) AS first_day,
       min(day) FILTER (WHERE purchase_events>0) OVER (PARTITION BY user_id) AS first_purchase_day
FROM daily;

-- Fixed day horizons exclude the initial UTC date. Purchase frequency counts days, not event copies.
CREATE OR REPLACE TEMP TABLE profile_part AS
SELECT user_id,first_day,first_purchase_day,
       max((date_diff('day',first_day,day)=1)::INT) AS active_d1,
       max((date_diff('day',first_day,day)=7)::INT) AS active_d7,
       max((date_diff('day',first_day,day)=30)::INT) AS active_d30,
       min(day) FILTER (WHERE day>first_day) AS next_active_day,
       max((purchase_events>0 AND date_diff('day',first_purchase_day,day)=1)::INT) AS purchase_d1,
       max((purchase_events>0 AND date_diff('day',first_purchase_day,day)=7)::INT) AS purchase_d7,
       max((purchase_events>0 AND date_diff('day',first_purchase_day,day)=30)::INT) AS purchase_d30,
       min(day) FILTER (WHERE purchase_events>0 AND day>first_purchase_day) AS next_purchase_day
FROM dates GROUP BY user_id,first_day,first_purchase_day;

CREATE OR REPLACE TEMP TABLE month_part AS
WITH activity AS (
    SELECT user_id,date_trunc('month',day)::DATE AS month,
           min(first_day) AS first_day,min(first_purchase_day) AS first_purchase_day,
           count(*) AS active_days,count(*) FILTER (WHERE purchase_events>0) AS purchase_days,
           sum(events)::BIGINT AS events,sum(purchase_events)::BIGINT AS purchase_events,
           sum(valued_events)::BIGINT AS valued_events,sum(recorded_value) AS recorded_value
    FROM dates GROUP BY user_id,month
), history AS (
    SELECT *,date_trunc('month',first_day)::DATE AS cohort_month,
           date_trunc('month',first_purchase_day)::DATE AS purchase_cohort,
           lag(month) OVER (PARTITION BY user_id ORDER BY month) AS previous_month,
           lead(month) OVER (PARTITION BY user_id ORDER BY month) AS next_month
    FROM activity
)
SELECT *,
       min(month) FILTER (WHERE purchase_events>0 AND month>purchase_cohort)
          OVER (PARTITION BY user_id) AS second_purchase_month,
       CASE WHEN month=cohort_month THEN 'New'
            WHEN previous_month=month-INTERVAL '1 month' THEN 'Consecutive'
            ELSE 'Reactivated' END AS lifecycle,
       CASE WHEN month=DATE '2020-02-01' THEN NULL
            ELSE coalesce(next_month=month+INTERVAL '1 month',false)::INT END AS next_month_return
FROM history;
