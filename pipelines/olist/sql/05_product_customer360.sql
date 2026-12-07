CREATE OR REPLACE TABLE `{project}.{products_dataset}.customer360`
CLUSTER BY customer_state, customer_segment AS
WITH order_agg AS (
  SELECT
    customer_unique_id,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(SUM(total_order_value), 2) AS lifetime_spend,
    ROUND(AVG(total_order_value), 2) AS avg_order_value,
    ROUND(AVG(avg_review_score), 2) AS avg_review_score,
    MAX(order_purchase_timestamp) AS last_order_at
  FROM `{project}.{curated_dataset}.order_facts`
  GROUP BY customer_unique_id
)
SELECT
  -- Hashed customer identifier for PII protection in Gold Data Product
  TO_HEX(SHA256(CAST(cm.customer_unique_id AS STRING))) AS customer_key_hash,
  cm.customer_state,
  cm.customer_segment,
  COALESCE(oa.order_count, 0) AS order_count,
  COALESCE(oa.lifetime_spend, 0.0) AS lifetime_spend,
  COALESCE(oa.avg_order_value, 0.0) AS avg_order_value,
  oa.avg_review_score,
  oa.last_order_at,
  CURRENT_TIMESTAMP() AS refreshed_at
FROM `{project}.{curated_dataset}.customer_master` cm
LEFT JOIN order_agg oa
  ON cm.customer_unique_id = oa.customer_unique_id;
