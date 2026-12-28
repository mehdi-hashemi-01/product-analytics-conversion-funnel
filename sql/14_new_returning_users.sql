-- One row per active user and UTC calendar month, within a user partition.
-- Monthly status depends only on earlier observed months.
WITH activity AS (
    SELECT month, user_id,
        count(DISTINCT event_time::DATE) AS active_days,
        count(DISTINCT user_session) FILTER (WHERE session_event_eligible) AS sessions,
        count(DISTINCT product_id) FILTER (WHERE event_type='view') AS products_viewed,
        sum(event_multiplicity)::BIGINT AS events,
        sum(CASE WHEN event_type='purchase' THEN event_multiplicity ELSE 0 END)::BIGINT AS purchase_events,
        sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
                 THEN event_multiplicity ELSE 0 END)::BIGINT AS valued_events,
        sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
                 THEN price*event_multiplicity ELSE 0 END) AS recorded_value
    FROM part GROUP BY month, user_id
), lifecycle AS (
    SELECT *,
        min(month) OVER (PARTITION BY user_id) AS first_month,
        min(month) FILTER (WHERE purchase_events>0) OVER (PARTITION BY user_id) AS first_purchase_month,
        lead(month) OVER (PARTITION BY user_id ORDER BY month) AS next_active_month
    FROM activity
), units AS (
    SELECT month, user_id, user_session, product_id,
        min(event_time) FILTER (WHERE event_type='view') AS first_view,
        min(event_time) FILTER (WHERE event_type='cart') AS first_cart,
        max(event_time) FILTER (WHERE event_type='cart') AS last_cart,
        max(event_time) FILTER (WHERE event_type='purchase') AS last_purchase
    FROM part WHERE session_event_eligible
    GROUP BY month, user_id, user_session, product_id
), ordered AS (
    SELECT DISTINCT p.month,p.user_id,p.user_session,p.product_id
    FROM part p JOIN units u USING(month,user_id,user_session,product_id)
    WHERE p.session_event_eligible AND p.event_type='cart'
      AND p.event_time>u.first_view AND p.event_time<u.last_purchase
), funnel AS (
    SELECT u.month,u.user_id,
        count(*) FILTER (WHERE first_view IS NOT NULL) AS views,
        count(*) FILTER (WHERE first_view<last_cart) AS adds,
        count(o.user_id) AS paths,
        count(first_cart) AS carts,
        count(*) FILTER (WHERE first_cart<last_purchase) AS finished
    FROM units u LEFT JOIN ordered o USING(month,user_id,user_session,product_id)
    GROUP BY u.month,u.user_id
)
SELECT l.month,l.user_id,l.first_month,
    CASE WHEN l.month=l.first_month THEN 'New' ELSE 'Returning' END AS user_type,
    CASE WHEN l.month=l.first_month THEN 'New'
         WHEN first_purchase_month<l.month THEN 'Returning / prior buyer'
         ELSE 'Returning / no prior purchase' END AS buyer_history,
    active_days,sessions,products_viewed,events,purchase_events,valued_events,recorded_value,
    (purchase_events>0)::INT AS buyer,
    (coalesce(first_purchase_month=l.month,false))::INT AS first_buyer,
    CASE WHEN l.month=DATE '2020-02-01' THEN NULL
         ELSE coalesce(next_active_month=l.month+INTERVAL '1 month',false)::INT END AS next_month_return,
    coalesce(views,0) AS views,coalesce(adds,0) AS adds,coalesce(paths,0) AS paths,
    coalesce(carts,0) AS carts,coalesce(finished,0) AS finished
FROM lifecycle l LEFT JOIN funnel f USING(month,user_id)
