"""Phase 0 offline unit tests: Olist schemas, SQL rendering, DDL rendering, and PII protection."""

from __future__ import annotations

import csv
from pathlib import Path

from infra.bigquery.reset_sandbox import load_env_config, render_ddl
from pipelines.olist.config import DATASET_DIR, SQL_DIR, OlistPipelineConfig
from pipelines.olist.elt_runner import ELT_STAGES, render_stage_sql
from pipelines.olist.schemas import OLIST_RAW_TABLES


def test_all_nine_olist_csv_headers_match_bq_schemas() -> None:
    """Every CSV in Dataset/ must exist and match the exact column order in OLIST_RAW_TABLES."""
    assert len(OLIST_RAW_TABLES) == 9
    for spec in OLIST_RAW_TABLES:
        csv_path = DATASET_DIR / spec.csv_filename
        assert csv_path.exists(), f"Missing dataset CSV: {csv_path}"
        with csv_path.open("r", encoding="utf-8-sig") as fh:
            reader = csv.reader(fh)
            header = next(reader)
        expected_cols = [field.name for field in spec.schema]
        assert header == expected_cols, f"Header mismatch in {spec.csv_filename}"


def test_ddl_renders_all_expected_tables_and_property_graph(monkeypatch) -> None:
    """BigQuery DDL template must render cleanly without unresolved placeholders."""
    monkeypatch.setenv("GCP_PROJECT_ID", "demo-proj")
    monkeypatch.setenv("GCS_BUCKET", "demo-bucket")
    cfg = load_env_config()
    statements = render_ddl(cfg)
    joined = "\n".join(statements)

    assert len(statements) == 20  # 4 schemas + 13 tables + 2 alters + 1 property graph
    pg_stmt = "CREATE OR REPLACE PROPERTY GRAPH `demo-proj.connectedops_ops.connectedops_graph`"
    assert pg_stmt in joined
    assert "{" not in joined
    assert "}" not in joined


def test_elt_sql_templates_render_and_hash_customer_pii() -> None:
    """All 7 Medallion SQL scripts render cleanly and customer360 hashes customer_unique_id."""
    cfg = OlistPipelineConfig(
        project="demo-proj",
        region="us-central1",
        location="us-central1",
        bucket="demo-bucket",
        raw_dataset="olist_raw",
        curated_dataset="olist_curated",
        products_dataset="olist_products",
        ops_dataset="connectedops_ops",
        max_bytes_elt=10_737_418_240,
    )
    assert len(ELT_STAGES) == 7
    for stage in ELT_STAGES:
        sql_path = Path(SQL_DIR) / stage.sql_filename
        assert sql_path.exists()
        rendered = render_stage_sql(sql_path, cfg)
        assert "{" not in rendered and "}" not in rendered
        if stage.target_table == "customer360":
            assert "TO_HEX(SHA256(" in rendered
            assert "customer_key_hash" in rendered
            assert "customer_zip_code_prefix" not in rendered
