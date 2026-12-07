CREATE OR REPLACE TABLE `{project}.{curated_dataset}.product_catalog`
CLUSTER BY category_en AS
SELECT
  p.product_id,
  COALESCE(p.product_category_name, 'sem_categoria') AS category_pt,
  COALESCE(t.product_category_name_english, p.product_category_name, 'uncategorized') AS category_en,
  -- Normalized spellings from raw 'product_name_lenght' and 'product_description_lenght'
  p.product_name_lenght AS product_name_length,
  p.product_description_lenght AS product_description_length,
  p.product_photos_qty,
  p.product_weight_g,
  p.product_length_cm,
  p.product_height_cm,
  p.product_width_cm,
  CURRENT_TIMESTAMP() AS updated_at
FROM `{project}.{raw_dataset}.products` p
LEFT JOIN `{project}.{raw_dataset}.category_translation` t
  ON p.product_category_name = t.product_category_name;
