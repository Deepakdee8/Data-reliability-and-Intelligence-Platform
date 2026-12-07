"""Shared configuration and telemetry helpers for the Olist GCP ELT pipeline."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google.cloud import bigquery

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = REPO_ROOT / "Dataset"
SQL_DIR = Path(__file__).resolve().parent / "sql"
PIPELINE_VERSION = "1.0.0"


@dataclass(frozen=True)
class OlistPipelineConfig:
    """Immutable settings resolved from .env for Olist ingestion and ELT execution."""

    project: str
    region: str
    location: str
    bucket: str
    raw_dataset: str
    curated_dataset: str
    products_dataset: str
    ops_dataset: str
    max_bytes_elt: int

    @classmethod
    def from_env(cls) -> OlistPipelineConfig:
        load_dotenv(REPO_ROOT / ".env")
        project = os.environ.get("GCP_PROJECT_ID", "").strip()
        bucket = os.environ.get("GCS_BUCKET", "").strip()
        if not project or not bucket:
            raise RuntimeError("GCP_PROJECT_ID and GCS_BUCKET must be set in .env or environment.")
        return cls(
            project=project,
            region=os.environ.get("GCP_REGION", "us-central1").strip(),
            location=os.environ.get("BQ_LOCATION", "us-central1").strip(),
            bucket=bucket,
            raw_dataset=os.environ.get("BQ_DATASET_RAW", "olist_raw").strip(),
            curated_dataset=os.environ.get("BQ_DATASET_CURATED", "olist_curated").strip(),
            products_dataset=os.environ.get("BQ_DATASET_PRODUCTS", "olist_products").strip(),
            ops_dataset=os.environ.get("BQ_DATASET_OPS", "connectedops_ops").strip(),
            max_bytes_elt=int(os.environ.get("BQ_MAX_BYTES_ELT", "10737418240")),
        )


def new_correlation_id(prefix: str = "corr") -> str:
    """Return a unique end-to-end correlation ID."""
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def make_query_job_config(
    cfg: OlistPipelineConfig,
    correlation_id: str,
    stage_name: str,
) -> bigquery.QueryJobConfig:
    """Construct a cost-bounded BigQuery QueryJobConfig with correlation labels."""
    return bigquery.QueryJobConfig(
        maximum_bytes_billed=cfg.max_bytes_elt,
        labels={
            "correlation_id": correlation_id.lower().replace("_", "-"),
            "component": "olist_elt",
            "stage": stage_name.lower().replace("_", "-"),
        },
    )


def record_pipeline_execution(
    bq_client: bigquery.Client,
    cfg: OlistPipelineConfig,
    *,
    execution_id: str,
    pipeline_id: str,
    correlation_id: str,
    stage_name: str,
    bq_job_ids: list[str],
    status: str,
    started_at: datetime,
    ended_at: datetime,
    rows_processed: int,
    bytes_billed: int,
    error_message: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Insert an execution telemetry record into connectedops_ops.pipeline_executions."""
    duration_sec = max(0.0, (ended_at - started_at).total_seconds())
    row = {
        "execution_id": execution_id,
        "pipeline_id": pipeline_id,
        "correlation_id": correlation_id,
        "stage_name": stage_name,
        "bq_job_ids": bq_job_ids,
        "status": status,
        "started_at": started_at.astimezone(UTC).isoformat(),
        "ended_at": ended_at.astimezone(UTC).isoformat(),
        "duration_sec": duration_sec,
        "rows_processed": rows_processed,
        "bytes_billed": bytes_billed,
        "pipeline_version": PIPELINE_VERSION,
        "error_message": error_message,
        "metadata_json": json.dumps(metadata or {}),
    }
    table_id = f"{cfg.project}.{cfg.ops_dataset}.pipeline_executions"
    errors = bq_client.insert_rows_json(table_id, [row])
    if errors:
        raise RuntimeError(f"Failed to record pipeline execution in {table_id}: {errors}")


def record_operational_signal(
    bq_client: bigquery.Client,
    cfg: OlistPipelineConfig,
    *,
    correlation_id: str,
    signal_type: str,
    canonical_entity_id: str,
    severity: str,
    state: str,
    source_system: str,
    source_ref: str,
    evidence_uri: str,
    summary: str,
    payload: dict[str, Any] | None = None,
    occurred_at: datetime | None = None,
) -> str:
    """Insert a normalized operational signal into connectedops_ops.operational_signals."""
    now = datetime.now(UTC)
    ts = (occurred_at or now).astimezone(UTC).isoformat()
    signal_id = f"sig-{uuid.uuid4().hex[:12]}"
    row = {
        "signal_id": signal_id,
        "correlation_id": correlation_id,
        "signal_type": signal_type,
        "canonical_entity_id": canonical_entity_id,
        "severity": severity,
        "state": state,
        "occurred_at": ts,
        "source_system": source_system,
        "source_ref": source_ref,
        "evidence_uri": evidence_uri,
        "summary": summary,
        "payload_json": json.dumps(payload or {}),
        "ingested_at": now.isoformat(),
    }
    table_id = f"{cfg.project}.{cfg.ops_dataset}.operational_signals"
    errors = bq_client.insert_rows_json(table_id, [row])
    if errors:
        raise RuntimeError(f"Failed to insert operational signal into {table_id}: {errors}")
    return signal_id
