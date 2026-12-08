"""Bootstrap and reset ConnectedOps BigQuery datasets, tables, and GCS sandbox prefixes."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from google.cloud import bigquery, storage
from google.cloud.exceptions import Conflict

REPO_ROOT = Path(__file__).resolve().parents[2]
DDL_PATH = Path(__file__).resolve().parent / "ddl_connectedops_ops.sql"

OPS_TABLES = [
    "knowledge_quality_issues",
    "pipeline_executions",
    "operational_signals",
    "dq_results",
    "investigations",
    "runbooks",
    "decisions",
    "recovery_actions",
    "learned_cases",
    "sla_risk_events",
    "change_assessments",
    "kg_edges",
    "kg_nodes",
]


def load_env_config() -> dict[str, str]:
    """Load configuration from .env with safe defaults."""
    load_dotenv(REPO_ROOT / ".env")
    project_id = os.environ.get("GCP_PROJECT_ID", "").strip()
    if not project_id:
        raise RuntimeError("GCP_PROJECT_ID must be configured in .env or environment.")
    return {
        "project": project_id,
        "location": os.environ.get("BQ_LOCATION", "us-central1").strip(),
        "bucket": os.environ.get("GCS_BUCKET", "").strip(),
        "raw_dataset": os.environ.get("BQ_DATASET_RAW", "olist_raw").strip(),
        "curated_dataset": os.environ.get("BQ_DATASET_CURATED", "olist_curated").strip(),
        "products_dataset": os.environ.get("BQ_DATASET_PRODUCTS", "olist_products").strip(),
        "ops_dataset": os.environ.get("BQ_DATASET_OPS", "connectedops_ops").strip(),
    }


def render_ddl(cfg: dict[str, str]) -> list[str]:
    """Render parameterized BigQuery DDL statements from ddl_connectedops_ops.sql."""
    raw_sql = DDL_PATH.read_text(encoding="utf-8")
    rendered = raw_sql.format(**cfg)
    statements: list[str] = []
    for chunk in rendered.split(";"):
        lines = [line for line in chunk.splitlines() if not line.strip().startswith("--")]
        stmt = "\n".join(lines).strip()
        if stmt:
            statements.append(stmt)
    return statements


def ensure_gcs_bucket(storage_client: storage.Client, bucket_name: str, location: str) -> None:
    """Create the regional GCS lakehouse/evidence bucket if it does not already exist."""
    if not bucket_name:
        raise RuntimeError("GCS_BUCKET must be configured in .env or environment.")
    bucket = storage_client.bucket(bucket_name)
    if bucket.exists():
        print(f"[OK] GCS bucket exists: gs://{bucket_name}")
        return
    bucket.storage_class = "STANDARD"
    bucket.iam_configuration.uniform_bucket_level_access_enabled = True
    try:
        storage_client.create_bucket(bucket, location=location)
        print(f"[CREATED] GCS bucket: gs://{bucket_name} (location={location})")
    except Conflict:
        print(f"[OK] GCS bucket already claimed/created: gs://{bucket_name}")


def bootstrap_gcp(cfg: dict[str, str], dry_run: bool = False) -> None:
    """Create regional GCS bucket, BigQuery schemas, operational tables, and Property Graph."""
    statements = render_ddl(cfg)
    if dry_run:
        print(f"[DRY-RUN] Bucket: gs://{cfg['bucket']} ({cfg['location']})")
        print(f"[DRY-RUN] Rendered {len(statements)} BigQuery DDL statements cleanly.")
        return

    storage_client = storage.Client(project=cfg["project"])
    ensure_gcs_bucket(storage_client, cfg["bucket"], cfg["location"])

    bq_client = bigquery.Client(project=cfg["project"], location=cfg["location"])
    for idx, stmt in enumerate(statements, start=1):
        job_config = bigquery.QueryJobConfig(
            labels={"component": "connectedops_bootstrap", "phase": "phase0"}
        )
        bq_client.query(stmt, job_config=job_config).result()
        first_line = stmt.splitlines()[0][:80]
        print(f"[{idx}/{len(statements)}] Applied: {first_line}")


def reset_operational_state(
    cfg: dict[str, str], include_medallion: bool = False, dry_run: bool = False
) -> None:
    """Truncate ConnectedOps operational tables and purge GCS evidence/runbook prefixes."""
    if dry_run:
        print(f"[DRY-RUN] Would truncate {len(OPS_TABLES)} ops tables in {cfg['ops_dataset']}.")
        if include_medallion:
            print("[DRY-RUN] Would also drop medallion tables in raw/curated/products.")
        return

    bq_client = bigquery.Client(project=cfg["project"], location=cfg["location"])
    for table in OPS_TABLES:
        fqn = f"{cfg['project']}.{cfg['ops_dataset']}.{table}"
        bq_client.query(f"TRUNCATE TABLE `{fqn}`").result()
        print(f"[TRUNCATED] {fqn}")

    storage_client = storage.Client(project=cfg["project"])
    bucket = storage_client.bucket(cfg["bucket"])
    if bucket.exists():
        for prefix in ("evidence/",):
            blobs = list(bucket.list_blobs(prefix=prefix))
            if blobs:
                bucket.delete_blobs(blobs)
                print(f"[CLEANED] Deleted {len(blobs)} objects under gs://{cfg['bucket']}/{prefix}")

    if include_medallion:
        for ds in (cfg["products_dataset"], cfg["curated_dataset"], cfg["raw_dataset"]):
            tables = list(bq_client.list_tables(f"{cfg['project']}.{ds}"))
            for t in tables:
                bq_client.delete_table(t.reference, not_found_ok=True)
                print(f"[DELETED] {t.full_table_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="ConnectedOps GCP sandbox bootstrap & reset CLI")
    parser.add_argument("--bootstrap", action="store_true", help="Create bucket, schemas, and DDLs")
    parser.add_argument(
        "--reset-ops", action="store_true", help="Truncate operational tables & evidence"
    )
    parser.add_argument(
        "--reset-all",
        action="store_true",
        help="Reset operational tables AND delete medallion tables",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Validate config and SQL without GCP calls"
    )
    args = parser.parse_args()

    cfg = load_env_config()
    if args.reset_all:
        reset_operational_state(cfg, include_medallion=True, dry_run=args.dry_run)
        bootstrap_gcp(cfg, dry_run=args.dry_run)
    elif args.reset_ops:
        reset_operational_state(cfg, include_medallion=False, dry_run=args.dry_run)
    else:
        bootstrap_gcp(cfg, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
