"""Stage local Olist CSV files to GCS and load them into BigQuery olist_raw."""

from __future__ import annotations

import argparse
import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path

from google.cloud import bigquery, storage

from pipelines.olist.config import (
    DATASET_DIR,
    OlistPipelineConfig,
    new_correlation_id,
    record_operational_signal,
    record_pipeline_execution,
)
from pipelines.olist.schemas import OLIST_RAW_TABLES, OlistTableSpec


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a local file without loading it all into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def upload_csv_if_needed(
    bucket: storage.Bucket,
    local_path: Path,
    gcs_object_path: str,
    force: bool = False,
) -> tuple[str, str]:
    """Upload CSV to GCS unless identical SHA-256 already exists; return (gs_uri, sha256)."""
    checksum = sha256_file(local_path)
    blob = bucket.blob(gcs_object_path)
    gs_uri = f"gs://{bucket.name}/{gcs_object_path}"

    if not force and blob.exists():
        blob.reload()
        existing_sha = (blob.metadata or {}).get("sha256")
        if existing_sha == checksum:
            print(f"[SKIP UPLOAD] {gs_uri} (sha256 match)")
            return gs_uri, checksum

    blob.metadata = {"sha256": checksum, "source": "olist_kaggle_local"}
    blob.upload_from_filename(str(local_path), content_type="text/csv")
    print(f"[UPLOADED] {local_path.name} -> {gs_uri}")
    return gs_uri, checksum


def load_gcs_csv_to_bq(
    bq_client: bigquery.Client,
    cfg: OlistPipelineConfig,
    spec: OlistTableSpec,
    gs_uri: str,
    correlation_id: str,
) -> tuple[str, int]:
    """Load a GCS CSV file into BigQuery olist_raw.<table_name> and return (job_id, rows)."""
    table_id = f"{cfg.project}.{cfg.raw_dataset}.{spec.table_name}"
    job_config = bigquery.LoadJobConfig(
        schema=list(spec.schema),
        source_format=bigquery.SourceFormat.CSV,
        skip_leading_rows=1,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        allow_quoted_newlines=spec.allow_quoted_newlines,
        labels={
            "correlation_id": correlation_id.lower().replace("_", "-"),
            "component": "olist_ingest",
            "table": spec.table_name,
        },
    )
    job = bq_client.load_table_from_uri(gs_uri, table_id, job_config=job_config)
    job.result()
    dest = bq_client.get_table(table_id)
    row_count = int(dest.num_rows or 0)
    print(f"[LOADED] {table_id}: {row_count:,} rows (job={job.job_id})")
    return str(job.job_id), row_count


def run_ingestion(
    cfg: OlistPipelineConfig,
    *,
    dataset_dir: Path = DATASET_DIR,
    force_upload: bool = False,
    dry_run: bool = False,
) -> dict[str, int]:
    """Stage all 9 Olist CSVs to GCS and load them into BigQuery raw dataset."""
    missing = [
        s.csv_filename
        for s in OLIST_RAW_TABLES
        if not (dataset_dir / s.csv_filename).exists()
    ]
    if missing:
        raise FileNotFoundError(f"Missing Olist CSV files in {dataset_dir}: {missing}")

    if dry_run:
        for spec in OLIST_RAW_TABLES:
            path = dataset_dir / spec.csv_filename
            print(
                f"[DRY-RUN] {spec.csv_filename} ({path.stat().st_size:,} bytes) -> "
                f"{cfg.project}.{cfg.raw_dataset}.{spec.table_name}"
            )
        return {s.table_name: 0 for s in OLIST_RAW_TABLES}

    correlation_id = new_correlation_id("ingest")
    execution_id = f"exec-{uuid.uuid4().hex[:12]}"
    started_at = datetime.now(UTC)
    bq_job_ids: list[str] = []
    row_counts: dict[str, int] = {}

    storage_client = storage.Client(project=cfg.project)
    bucket = storage_client.bucket(cfg.bucket)
    bq_client = bigquery.Client(project=cfg.project, location=cfg.location)

    try:
        for spec in OLIST_RAW_TABLES:
            local_path = dataset_dir / spec.csv_filename
            gcs_path = f"raw/olist/v1/{spec.csv_filename}"
            gs_uri, _ = upload_csv_if_needed(bucket, local_path, gcs_path, force=force_upload)
            job_id, rows = load_gcs_csv_to_bq(bq_client, cfg, spec, gs_uri, correlation_id)
            bq_job_ids.append(job_id)
            row_counts[spec.table_name] = rows

        ended_at = datetime.now(UTC)
        total_rows = sum(row_counts.values())
        record_pipeline_execution(
            bq_client,
            cfg,
            execution_id=execution_id,
            pipeline_id="pipeline://olist/ingest_raw",
            correlation_id=correlation_id,
            stage_name="ingest_raw",
            bq_job_ids=bq_job_ids,
            status="SUCCEEDED",
            started_at=started_at,
            ended_at=ended_at,
            rows_processed=total_rows,
            bytes_billed=0,
            metadata={"row_counts": row_counts, "bucket": cfg.bucket},
        )
        record_operational_signal(
            bq_client,
            cfg,
            correlation_id=correlation_id,
            signal_type="Event",
            canonical_entity_id="pipeline://olist/ingest_raw",
            severity="INFO",
            state="SUCCEEDED",
            source_system="olist_ingest_runner",
            source_ref=execution_id,
            evidence_uri=f"gs://{cfg.bucket}/raw/olist/v1/",
            summary=f"Loaded {len(row_counts)} Olist raw tables ({total_rows:,} total rows).",
            payload={"row_counts": row_counts},
        )
        return row_counts
    except Exception as exc:
        ended_at = datetime.now(UTC)
        record_pipeline_execution(
            bq_client,
            cfg,
            execution_id=execution_id,
            pipeline_id="pipeline://olist/ingest_raw",
            correlation_id=correlation_id,
            stage_name="ingest_raw",
            bq_job_ids=bq_job_ids,
            status="FAILED",
            started_at=started_at,
            ended_at=ended_at,
            rows_processed=sum(row_counts.values()),
            bytes_billed=0,
            error_message=str(exc),
        )
        raise


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest Olist CSVs into GCS and BigQuery olist_raw"
    )
    parser.add_argument(
        "--force-upload", action="store_true", help="Re-upload CSVs ignoring SHA-256"
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate files and schemas only")
    args = parser.parse_args()

    cfg = OlistPipelineConfig.from_env()
    run_ingestion(cfg, force_upload=args.force_upload, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
