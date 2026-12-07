"""Explicit BigQuery schema specifications for all 9 Olist E-Commerce CSV datasets."""

from __future__ import annotations

from dataclasses import dataclass

from google.cloud import bigquery


@dataclass(frozen=True)
class OlistTableSpec:
    """Mapping between a local Olist CSV file and its BigQuery raw table schema."""

    csv_filename: str
    table_name: str
    schema: tuple[bigquery.SchemaField, ...]
    allow_quoted_newlines: bool = False


OLIST_RAW_TABLES: tuple[OlistTableSpec, ...] = (
    OlistTableSpec(
        csv_filename="olist_customers_dataset.csv",
        table_name="customers",
        schema=(
            bigquery.SchemaField("customer_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("customer_unique_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("customer_zip_code_prefix", "STRING"),
            bigquery.SchemaField("customer_city", "STRING"),
            bigquery.SchemaField("customer_state", "STRING"),
        ),
    ),
    OlistTableSpec(
        csv_filename="olist_geolocation_dataset.csv",
        table_name="geolocation",
        schema=(
            bigquery.SchemaField("geolocation_zip_code_prefix", "STRING"),
            bigquery.SchemaField("geolocation_lat", "FLOAT64"),
            bigquery.SchemaField("geolocation_lng", "FLOAT64"),
            bigquery.SchemaField("geolocation_city", "STRING"),
            bigquery.SchemaField("geolocation_state", "STRING"),
        ),
    ),
    OlistTableSpec(
        csv_filename="olist_orders_dataset.csv",
        table_name="orders",
        schema=(
            bigquery.SchemaField("order_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("customer_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("order_status", "STRING"),
            bigquery.SchemaField("order_purchase_timestamp", "TIMESTAMP"),
            bigquery.SchemaField("order_approved_at", "TIMESTAMP"),
            bigquery.SchemaField("order_delivered_carrier_date", "TIMESTAMP"),
            bigquery.SchemaField("order_delivered_customer_date", "TIMESTAMP"),
            bigquery.SchemaField("order_estimated_delivery_date", "TIMESTAMP"),
        ),
    ),
    OlistTableSpec(
        csv_filename="olist_order_items_dataset.csv",
        table_name="order_items",
        schema=(
            bigquery.SchemaField("order_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("order_item_id", "INT64", mode="REQUIRED"),
            bigquery.SchemaField("product_id", "STRING"),
            bigquery.SchemaField("seller_id", "STRING"),
            bigquery.SchemaField("shipping_limit_date", "TIMESTAMP"),
            bigquery.SchemaField("price", "FLOAT64"),
            bigquery.SchemaField("freight_value", "FLOAT64"),
        ),
    ),
    OlistTableSpec(
        csv_filename="olist_order_payments_dataset.csv",
        table_name="order_payments",
        schema=(
            bigquery.SchemaField("order_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("payment_sequential", "INT64"),
            bigquery.SchemaField("payment_type", "STRING"),
            bigquery.SchemaField("payment_installments", "INT64"),
            bigquery.SchemaField("payment_value", "FLOAT64"),
        ),
    ),
    OlistTableSpec(
        csv_filename="olist_order_reviews_dataset.csv",
        table_name="order_reviews",
        allow_quoted_newlines=True,
        schema=(
            bigquery.SchemaField("review_id", "STRING"),
            bigquery.SchemaField("order_id", "STRING"),
            bigquery.SchemaField("review_score", "INT64"),
            bigquery.SchemaField("review_comment_title", "STRING"),
            bigquery.SchemaField("review_comment_message", "STRING"),
            bigquery.SchemaField("review_creation_date", "TIMESTAMP"),
            bigquery.SchemaField("review_answer_timestamp", "TIMESTAMP"),
        ),
    ),
    OlistTableSpec(
        csv_filename="olist_products_dataset.csv",
        table_name="products",
        schema=(
            bigquery.SchemaField("product_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("product_category_name", "STRING"),
            # Source CSV preserves exact spelling 'lenght'
            bigquery.SchemaField("product_name_lenght", "INT64"),
            bigquery.SchemaField("product_description_lenght", "INT64"),
            bigquery.SchemaField("product_photos_qty", "INT64"),
            bigquery.SchemaField("product_weight_g", "INT64"),
            bigquery.SchemaField("product_length_cm", "INT64"),
            bigquery.SchemaField("product_height_cm", "INT64"),
            bigquery.SchemaField("product_width_cm", "INT64"),
        ),
    ),
    OlistTableSpec(
        csv_filename="olist_sellers_dataset.csv",
        table_name="sellers",
        schema=(
            bigquery.SchemaField("seller_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("seller_zip_code_prefix", "STRING"),
            bigquery.SchemaField("seller_city", "STRING"),
            bigquery.SchemaField("seller_state", "STRING"),
        ),
    ),
    OlistTableSpec(
        csv_filename="product_category_name_translation.csv",
        table_name="category_translation",
        schema=(
            bigquery.SchemaField("product_category_name", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("product_category_name_english", "STRING"),
        ),
    ),
)
