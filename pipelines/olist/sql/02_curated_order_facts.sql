CREATE OR REPLACE TABLE `{project}.{curated_dataset}.order_facts`
PARTITION BY DATE(order_purchase_timestamp)
CLUSTER BY order_status, customer_unique_id AS
WITH item_agg AS (
  SELECT
    order_id,
    COUNT(*) AS item_count,
    ROUND(SUM(COALESCE(price, 0.0)), 2) AS items_price,
    ROUND(SUM(COALESCE(freight_value, 0.0)), 2) AS freight_total
  FROM `{project}.{raw_dataset}.order_items`
  GROUP BY order_id
),
pay_agg AS (
  SELECT
    order_id,
    ROUND(SUM(COALESCE(payment_value, 0.0)), 2) AS total_order_value,
    ARRAY_AGG(payment_type IGNORE NULLS ORDER BY payment_sequential ASC LIMIT 1)[SAFE_OFFSET(0)] AS primary_payment_type
  FROM `{project}.{raw_dataset}.order_payments`
  GROUP BY order_id
),
rev_agg AS (
  SELECT
    order_id,
    ROUND(AVG(CAST(review_score AS FLOAT64)), 2) AS avg_review_score
  FROM `{project}.{raw_dataset}.order_reviews`
  GROUP BY order_id
)
SELECT
  o.order_id,
  o.customer_id,
  c.customer_unique_id,
  o.order_status,
  o.order_purchase_timestamp,
  o.order_approved_at,
  o.order_delivered_carrier_date,
  o.order_delivered_customer_date,
  o.order_estimated_delivery_date,
  COALESCE(i.item_count, 0) AS item_count,
  COALESCE(i.items_price, 0.0) AS items_price,
  COALESCE(i.freight_total, 0.0) AS freight_total,
  COALESCE(p.total_order_value, 0.0) AS total_order_value,
  COALESCE(p.primary_payment_type, 'unknown') AS primary_payment_type,
  r.avg_review_score,
  TIMESTAMP_DIFF(o.order_delivered_customer_date, o.order_estimated_delivery_date, HOUR) AS delivery_delay_hours,
  CURRENT_TIMESTAMP() AS updated_at
FROM `{project}.{raw_dataset}.orders` o
JOIN `{project}.{raw_dataset}.customers` c
  ON o.customer_id = c.customer_id
LEFT JOIN item_agg i
  ON o.order_id = i.order_id
LEFT JOIN pay_agg p
  ON o.order_id = p.order_id
LEFT JOIN rev_agg r
  ON o.order_id = r.order_id;
