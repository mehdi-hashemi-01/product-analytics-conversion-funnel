-- Run independently for each user partition. No future information enters the profile.
WITH history AS (
 SELECT user_id,
   count(DISTINCT event_time::DATE) AS active_days,
   count(DISTINCT user_session) FILTER (WHERE session_event_eligible) AS sessions,
   sum(event_multiplicity)::BIGINT AS events,
   count(DISTINCT product_id) FILTER (WHERE event_type='view') AS products_viewed,
   count(DISTINCT event_time::DATE) FILTER (WHERE event_type='cart') AS cart_days,
   count(DISTINCT event_time::DATE) FILTER (WHERE event_type='purchase') AS purchase_days,
   date_diff('day',max(event_time)::DATE,DATE '2020-02-01') AS days_since_activity,
   date_diff('day',max(event_time) FILTER (WHERE event_type='cart')::DATE,DATE '2020-02-01') AS cart_age,
   date_diff('day',max(event_time) FILTER (WHERE event_type='purchase')::DATE,DATE '2020-02-01') AS recency,
   sum(CASE WHEN event_type='purchase' THEN event_multiplicity ELSE 0 END)::BIGINT AS purchases,
   sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
       THEN event_multiplicity ELSE 0 END)::BIGINT AS valued,
   sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
       THEN price*event_multiplicity ELSE 0 END) AS amount
 FROM part WHERE event_time < TIMESTAMP '2020-02-01' GROUP BY user_id
), outcomes AS (
 SELECT user_id, 1 AS returned, max((event_type='purchase')::INT) AS buyer,
   count(DISTINCT event_time::DATE) AS feb_days
 FROM part WHERE event_time>=TIMESTAMP '2020-02-01' GROUP BY user_id
), units AS (
 SELECT user_id,user_session,product_id,
   min(event_time) FILTER (WHERE event_type='view') AS first_view,
   min(event_time) FILTER (WHERE event_type='cart') AS first_cart,
   max(event_time) FILTER (WHERE event_type='purchase') AS last_purchase
 FROM part WHERE session_event_eligible AND event_time>=TIMESTAMP '2020-02-01'
 GROUP BY user_id,user_session,product_id
), ordered AS (
 SELECT DISTINCT p.user_id,p.user_session,p.product_id
 FROM part p JOIN units u USING(user_id,user_session,product_id)
 WHERE p.session_event_eligible AND p.event_type='cart'
 AND p.event_time>u.first_view AND p.event_time<u.last_purchase
), after_view AS (
 SELECT DISTINCT p.user_id,p.user_session,p.product_id
 FROM part p JOIN units u USING(user_id,user_session,product_id)
 WHERE p.session_event_eligible AND p.event_type='cart' AND p.event_time>u.first_view
), funnel AS (
 SELECT u.user_id, count(*) FILTER(WHERE first_view IS NOT NULL) AS views,
   count(a.user_id) AS adds, count(o.user_id) AS paths,
   count(first_cart) AS carts, count(*) FILTER(WHERE first_cart<last_purchase) AS finished
 FROM units u LEFT JOIN after_view a USING(user_id,user_session,product_id)
 LEFT JOIN ordered o USING(user_id,user_session,product_id) GROUP BY u.user_id
)
SELECT h.*, coalesce(returned,0) AS returned, coalesce(buyer,0) AS buyer,
 coalesce(feb_days,0) AS feb_days, coalesce(views,0) AS views,
 coalesce(adds,0) AS adds, coalesce(paths,0) AS paths,
 coalesce(carts,0) AS carts, coalesce(finished,0) AS finished
FROM history h LEFT JOIN outcomes USING(user_id) LEFT JOIN funnel USING(user_id)
