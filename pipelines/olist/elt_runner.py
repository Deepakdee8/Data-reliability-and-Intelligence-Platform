"""Execute Olist BigQuery SQL Medallion transformations with execution & signal telemetry."""

from __future__ import annotations

import argparse
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from google.cloud import bigquery

from pipelines.olist.config import (
    SQL_DIR,
    OlistPipelineConfig,
    make_query_job_config,
    new_correlation_id,
    record_operational_signal,
    record_pipeline_execution,
)


@dataclass(frozen=True)
class EltStageSpec:
    """Topological transformation stage executed against BigQuery."""

    stage_group: str  # curated | products
    pipeline_id: str
    stage_name: str
    sql_filename: str
    target_dataset_attr: str
    target_table: str


ELT_STAGES: tuple[EltStageSpec, ...] = (
    EltStageSpec(
        stage_group="curated",
        pipeline_id="pipeline://olist/curated_transforms",
        stage_name="curated_customer_master",
        sql_filename="01_curated_customer_master.sql",
        target_dataset_attr="curated_dataset",
        target_table="customer_master",
    ),
    EltStageSpec(
        stage_group="curated",
        pipeline_id="pipeline://olist/curated_transforms",
        stage_name="curated_order_facts",
        sql_filename="02_curated_order_facts.sql",
        target_dataset_attr="curated_dataset",
        target_table="order_facts",
    ),
    EltStageSpec(
        stage_group="curated",
        pipeline_id="pipeline://olist/curated_transforms",
        stage_name="curated_seller_performance",
        sql_filename="03_curated_seller_performance.sql",
        target_dataset_attr="curated_dataset",
        target_table="seller_performance",
    ),
    EltStageSpec(
        stage_group="curated",
        pipeline_id="pipeline://olist/curated_transforms",
        stage_name="curated_product_catalog",
        sql_filename="04_curated_product_catalog.sql",
        target_dataset_attr="curated_dataset",
        target_table="product_catalog",
    ),
    EltStageSpec(
        stage_group="products",
        pipeline_id="pipeline://olist/product_customer360",
        stage_name="product_customer360",
        sql_filename="05_product_customer360.sql",
        target_dataset_attr="products_dataset",
        target_table="customer360",
    ),
    EltStageSpec(
        stage_group="products",
        pipeline_id="pipeline://olist/product_commercial_analytics",
        stage_name="product_commercial_analytics",
        sql_filename="06_product_commercial_analytics.sql",
        target_dataset_attr="products_dataset",
        target_table="commercial_analytics",
    ),
    EltStageSpec(
        stage_group="products",
        pipeline_id="pipeline://olist/product_delivery_sla",
        stage_name="product_delivery_sla_mart",
        sql_filename="07_product_delivery_sla_mart.sql",
        target_dataset_attr="products_dataset",
        target_table="delivery_sla_mart",
    ),
)


def render_stage_sql(sql_path: Path, cfg: OlistPipelineConfig) -> str:
    """Substitute dataset/project placeholders in a Medallion SQL template."""
    template = sql_path.read_text(encoding="utf-8")
    return template.format(
        project=cfg.project,
        raw_dataset=cfg.raw_dataset,
        curated_dataset=cfg.curated_dataset,
        products_dataset=cfg.products_dataset,
        ops_dataset=cfg.ops_dataset,
    )


def run_elt(
    cfg: OlistPipelineConfig,
    *,
    stage_filter: str = "all",
    correlation_id: str | None = None,
    dry_run: bool = False,
) -> list[dict[str, object]]:
    """Run selected Medallion SQL stages in order and log telemetry into connectedops_ops."""
    selected = [
        s for s in ELT_STAGES if stage_filter == "all" or s.stage_group == stage_filter
    ]
    if not selected:
        raise ValueError(f"Unsupported stage filter: {stage_filter}")

    corr_id = correlation_id or new_correlation_id("elt")
    results: list[dict[str, object]] = []

    if dry_run:
        for stage in selected:
            sql_text = render_stage_sql(SQL_DIR / stage.sql_filename, cfg)
            print(f"[DRY-RUN] {stage.pipeline_id} -> {stage.stage_name} ({len(sql_text)} chars)")
            results.append({"stage": stage.stage_name, "status": "DRY_RUN"})
        return results

    bq_client = bigquery.Client(project=cfg.project, location=cfg.location)

    for stage in selected:
        execution_id = f"exec-{uuid.uuid4().hex[:12]}"
        started_at = datetime.now(UTC)
        sql_text = render_stage_sql(SQL_DIR / stage.sql_filename, cfg)
        target_ds = getattr(cfg, stage.target_dataset_attr)
        target_fqn = f"{cfg.project}.{target_ds}.{stage.target_table}"
        job_config = make_query_job_config(cfg, corr_id, stage.stage_name)

        try:
            job = bq_client.query(sql_text, job_config=job_config)
            job.result()
            ended_at = datetime.now(UTC)
            table_meta = bq_client.get_table(target_fqn)
            row_count = int(table_meta.num_rows or 0)
            bytes_billed = int(job.total_bytes_billed or 0)

            record_pipeline_execution(
                bq_client,
                cfg,
                execution_id=execution_id,
                pipeline_id=stage.pipeline_id,
                correlation_id=corr_id,
                stage_name=stage.stage_name,
                bq_job_ids=[str(job.job_id)],
                status="SUCCEEDED",
                started_at=started_at,
                ended_at=ended_at,
                rows_processed=row_count,
                bytes_billed=bytes_billed,
                metadata={"target_table": target_fqn},
            )
            record_operational_signal(
                bq_client,
                cfg,
                correlation_id=corr_id,
                signal_type="Event",
                canonical_entity_id=stage.pipeline_id,
                severity="INFO",
                state="SUCCEEDED",
                source_system="olist_elt_runner",
                source_ref=str(job.job_id),
                evidence_uri=f"bq://{target_fqn}",
                summary=(
                    f"Stage {stage.stage_name} completed "
                    f"({row_count:,} rows, {bytes_billed:,} bytes billed)."
                ),
                payload={"stage_name": stage.stage_name, "rows": row_count, "job_id": job.job_id},
            )
            print(
                f"[SUCCEEDED] {stage.stage_name} -> {target_fqn}: "
                f"{row_count:,} rows, {bytes_billed / (1024 * 1024):.2f} MiB billed"
            )
            results.append(
                {
                    "execution_id": execution_id,
                    "pipeline_id": stage.pipeline_id,
                    "stage": stage.stage_name,
                    "status": "SUCCEEDED",
                    "rows": row_count,
                    "bytes_billed": bytes_billed,
                    "bq_job_id": str(job.job_id),
                }
            )
        except Exception as exc:
            ended_at = datetime.now(UTC)
            record_pipeline_execution(
                bq_client,
                cfg,
                execution_id=execution_id,
                pipeline_id=stage.pipeline_id,
                correlation_id=corr_id,
                stage_name=stage.stage_name,
                bq_job_ids=[],
                status="FAILED",
                started_at=started_at,
                ended_at=ended_at,
                rows_processed=0,
                bytes_billed=0,
                error_message=str(exc),
                metadata={"target_table": target_fqn},
            )
            record_operational_signal(
                bq_client,
                cfg,
                correlation_id=corr_id,
                signal_type="Alert",
                canonical_entity_id=stage.pipeline_id,
                severity="CRITICAL",
                state="FAILED",
                source_system="olist_elt_runner",
                source_ref=execution_id,
                evidence_uri=f"bq://{target_fqn}",
                summary=f"Stage {stage.stage_name} failed: {exc}",
                payload={"stage_name": stage.stage_name, "error": str(exc)},
            )
            raise

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Olist BigQuery Medallion ELT stages")
    parser.add_argument(
        "--stage",
        choices=("all", "curated", "products"),
        default="all",
        help="Run curated, products, or all transformation stages",
    )
    parser.add_argument("--correlation-id", default=None, help="Optional correlation ID")
    parser.add_argument("--dry-run", action="store_true", help="Render SQL without executing")
    args = parser.parse_args()

    cfg = OlistPipelineConfig.from_env()
    run_elt(
        cfg,
        stage_filter=args.stage,
        correlation_id=args.correlation_id,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
