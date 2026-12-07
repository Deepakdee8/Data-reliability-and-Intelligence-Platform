CREATE OR REPLACE TABLE `{project}.{products_dataset}.commercial_analytics`
CLUSTER BY order_month, customer_state AS
WITH item_product AS (
  SELECT
    oi.order_id,
    oi.price,
    oi.freight_value,
    COALESCE(pc.category_en, 'uncategorized') AS category_en
  FROM `{project}.{raw_dataset}.order_items` oi
  LEFT JOIN `{project}.{curated_dataset}.product_catalog` pc
    ON oi.product_id = pc.product_id
)
SELECT
  FORMAT_TIMESTAMP('%Y-%m', ofa.order_purchase_timestamp) AS order_month,
  ip.category_en,
  cm.customer_state,
  COUNT(DISTINCT ofa.order_id) AS order_count,
  COUNT(DISTINCT ofa.customer_unique_id) AS unique_customers,
  ROUND(SUM(COALESCE(ip.price, 0.0)), 2) AS gross_merchandise_value,
  ROUND(SUM(COALESCE(ip.freight_value, 0.0)), 2) AS freight_total,
  ROUND(AVG(ofa.avg_review_score), 2) AS avg_review_score,
  CURRENT_TIMESTAMP() AS refreshed_at
FROM `{project}.{curated_dataset}.order_facts` ofa
JOIN item_product ip
  ON ofa.order_id = ip.order_id
JOIN `{project}.{curated_dataset}.customer_master` cm
  ON ofa.customer_unique_id = cm.customer_unique_id
GROUP BY order_month, ip.category_en, cm.customer_state;
