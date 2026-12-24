-- Each partition contains every event for its products. Keep timestamp ties explicit.
WITH marked AS (
 SELECT *, min(event_time) OVER w AS first_event,
   min(event_time) FILTER (WHERE event_type='view') OVER w AS first_view,
   max(event_time) FILTER (WHERE event_type='purchase') OVER w AS last_purchase
 FROM read_parquet(?)
 WINDOW w AS (PARTITION BY user_id, user_session, product_id)
), flags AS (
 SELECT *, event_type='view' AND event_time=first_view AS anchor,
        event_type='cart' AND event_time>first_view AS ordered_cart
 FROM marked WHERE first_view IS NOT NULL
), units AS (
 SELECT user_id,user_session,product_id, strftime(first_event,'%Y-%m') AS period,
   min(price) FILTER (WHERE anchor) AS lo, max(price) FILTER (WHERE anchor) AS hi,
   bool_and(coalesce(price_eligible AND isfinite(price) AND price>=0,false)) FILTER (WHERE anchor) AS usable,
   bool_or(ordered_cart) AS added,
   bool_or(coalesce(ordered_cart AND event_time<last_purchase,false)) AS completed
 FROM flags GROUP BY user_id,user_session,product_id,first_event
), labeled AS (
 SELECT *, CASE WHEN lo<>hi THEN 'Ambiguous' WHEN NOT usable THEN 'Invalid'
                WHEN lo=0 THEN 'Zero' ELSE 'Positive' END AS quality
 FROM units
)
SELECT product_id,period,quality,CASE WHEN quality='Positive' THEN lo END AS exposure,
 count(*) AS views, count(*) FILTER (WHERE added) AS carts,
 count(*) FILTER (WHERE completed) AS purchases
FROM labeled GROUP BY 1,2,3,4
