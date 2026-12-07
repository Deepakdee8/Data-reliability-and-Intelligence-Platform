CREATE OR REPLACE TABLE `{project}.{curated_dataset}.seller_performance`
CLUSTER BY seller_state AS
WITH seller_orders AS (
  SELECT
    oi.seller_id,
    oi.order_id,
    oi.price,
    oi.freight_value,
    o.order_status,
    o.order_delivered_carrier_date,
    oi.shipping_limit_date,
    r.review_score
  FROM `{project}.{raw_dataset}.order_items` oi
  JOIN `{project}.{raw_dataset}.orders` o
    ON oi.order_id = o.order_id
  LEFT JOIN `{project}.{raw_dataset}.order_reviews` r
    ON oi.order_id = r.order_id
)
SELECT
  s.seller_id,
  LOWER(TRIM(s.seller_city)) AS seller_city,
  UPPER(TRIM(s.seller_state)) AS seller_state,
  COUNT(DISTINCT so.order_id) AS order_count,
  ROUND(SUM(COALESCE(so.price, 0.0)), 2) AS total_gmv,
  ROUND(AVG(CAST(so.review_score AS FLOAT64)), 2) AS avg_review_score,
  ROUND(
    SAFE_DIVIDE(
      COUNTIF(so.order_delivered_carrier_date IS NOT NULL AND so.order_delivered_carrier_date <= so.shipping_limit_date),
      COUNTIF(so.order_delivered_carrier_date IS NOT NULL)
    ),
    4
  ) AS on_time_shipment_rate,
  CURRENT_TIMESTAMP() AS updated_at
FROM `{project}.{raw_dataset}.sellers` s
LEFT JOIN seller_orders so
  ON s.seller_id = so.seller_id
GROUP BY s.seller_id, seller_city, seller_state;
