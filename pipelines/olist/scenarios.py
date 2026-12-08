"""Deterministic baseline seeder & scenario generator for Olist ConnectedOps stories."""

from __future__ import annotations

import argparse
import uuid
from datetime import UTC, datetime, timedelta

from google.cloud import bigquery

from pipelines.olist.config import (
    OlistPipelineConfig,
    new_correlation_id,
    record_pipeline_execution,
)

BASELINE_DURATIONS_SEC: dict[str, list[float]] = {
    "pipeline://olist/ingest_raw": [18.0, 19.5, 20.1, 21.0, 22.4, 24.0, 25.2],
    "pipeline://olist/curated_transforms": [12.0, 13.0, 13.4, 14.0, 14.8, 16.0, 17.5],
    "pipeline://olist/product_customer360": [8.0, 8.5, 9.0, 9.2, 9.8, 10.5, 11.4],
    "pipeline://olist/product_commercial_analytics": [7.0, 7.4, 7.9, 8.2, 8.8, 9.6, 10.2],
    "pipeline://olist/product_delivery_sla": [9.0, 9.5, 10.1, 10.4, 11.0, 11.8, 12.6],
}


def seed_execution_history(cfg: OlistPipelineConfig, days: int = 7) -> int:
    """Seed clean historical execution baselines across Olist pipelines for DO-05 SLA math."""
    bq_client = bigquery.Client(project=cfg.project, location=cfg.location)
    now = datetime.now(UTC)
    inserted = 0

    for pipeline_id, durations in BASELINE_DURATIONS_SEC.items():
        stage_name = pipeline_id.rsplit("/", 1)[-1]
        for idx, dur in enumerate(durations[:days]):
            started = now - timedelta(days=idx + 1, minutes=30)
            ended = started + timedelta(seconds=dur)
            record_pipeline_execution(
                bq_client,
                cfg,
                execution_id=f"hist-{uuid.uuid4().hex[:10]}",
                pipeline_id=pipeline_id,
                correlation_id=new_correlation_id("hist"),
                stage_name=stage_name,
                bq_job_ids=[f"hist-job-{idx}"],
                status="SUCCEEDED",
                started_at=started,
                ended_at=ended,
                rows_processed=95000,
                bytes_billed=1048576,
                metadata={"seeded_baseline": True},
            )
            inserted += 1

    print(
        f"[SEEDED] {inserted} historical pipeline execution records "
        f"into {cfg.ops_dataset}.pipeline_executions"
    )
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ConnectedOps Olist baseline & demo scenario runner"
    )
    parser.add_argument(
        "--seed-history",
        action="store_true",
        help="Insert 7 days of historical baseline executions for DO-05 calculations",
    )
    args = parser.parse_args()

    cfg = OlistPipelineConfig.from_env()
    if args.seed_history:
        seed_execution_history(cfg)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
