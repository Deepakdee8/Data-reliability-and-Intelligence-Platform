CREATE OR REPLACE TABLE `{project}.{products_dataset}.delivery_sla_mart`
CLUSTER BY order_month, seller_state, customer_state AS
WITH order_routes AS (
  SELECT DISTINCT
    oi.order_id,
    sp.seller_state,
    cm.customer_state,
    FORMAT_TIMESTAMP('%Y-%m', ofa.order_purchase_timestamp) AS order_month,
    ofa.delivery_delay_hours,
    TIMESTAMP_DIFF(ofa.order_delivered_customer_date, ofa.order_purchase_timestamp, HOUR) / 24.0 AS delivery_days
  FROM `{project}.{curated_dataset}.order_facts` ofa
  JOIN `{project}.{raw_dataset}.order_items` oi
    ON ofa.order_id = oi.order_id
  JOIN `{project}.{curated_dataset}.seller_performance` sp
    ON oi.seller_id = sp.seller_id
  JOIN `{project}.{curated_dataset}.customer_master` cm
    ON ofa.customer_unique_id = cm.customer_unique_id
  WHERE ofa.order_status = 'delivered'
    AND ofa.order_delivered_customer_date IS NOT NULL
)
SELECT
  order_month,
  seller_state,
  customer_state,
  COUNT(*) AS delivered_orders,
  ROUND(SAFE_DIVIDE(COUNTIF(COALESCE(delivery_delay_hours, 0) <= 0), COUNT(*)), 4) AS on_time_rate,
  ROUND(APPROX_QUANTILES(delivery_days, 100)[OFFSET(95)], 2) AS p95_delivery_days,
  CURRENT_TIMESTAMP() AS refreshed_at
FROM order_routes
GROUP BY order_month, seller_state, customer_state;
