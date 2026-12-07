# How We Built ConnectedOps — Step-by-Step Engineering Log

This document is a living engineering journal tracking how **ConnectedOps (Data Reliability & Intelligence Platform)** was designed, implemented, debugged, and verified from scratch.

**Active GCP Project:** `project-55cb9692-1b4c-426d-bd2` (`us-central1`)  
**Repository:** `https://github.com/Deepakdee8/Data-reliability-and-Intelligence-Platform.git`

---

## Stage 0: Discovery, Architecture & Planning

### Decisions Made
1. **Neuro-Symbolic Control Plane (`L0–L3`)**: Deterministic Python services and BigQuery SQL handle all graph traversal, signal correlation, DQ impact scoring, SLA math, breaking-change detection, and policy gates. Google ADK (`gemini-2.5-pro`) only explains, synthesizes, and ranks *after* deterministic tool retrieval, validated by a post-generation `CitationGuard`.
2. **Real GCP Data Pipeline over Olist Dataset**: Mapped the 9 Kaggle Olist E-Commerce CSVs in `Dataset/` into a Medallion + Data Product hierarchy (`olist_raw` -> `olist_curated` -> `olist_products`: `customer360`, `commercial_analytics`, `delivery_sla_mart`) using a Python ELT runner executing real BigQuery SQL (avoiding Cloud Composer idle cost for V1).
3. **Single-Region Co-location (`us-central1`)**: Co-located BigQuery datasets, Cloud Storage, Dataplex, Data Lineage API, and Vertex AI in `us-central1` to eliminate cross-region egress and keep Free Trial ($300 credit) usage predictable.
4. **PII Protection**: Replaced raw `customer_unique_id` and `customer_zip_code_prefix` in Gold `olist_products.customer360` with `TO_HEX(SHA256(...)) AS customer_key_hash`.
5. **Local-First Parity & UI**: FastAPI + Hexagonal Ports & Adapters running locally against live GCP services; Vite + React + TypeScript + Tailwind + `@xyflow/react` Portal UI in **Google Cloud Console Light Theme**; `AUTH_MODE=local_header` locally (`iap_jwt` on Cloud Run); `LocalActionAdapter` locally (`CloudWorkflows` in Phase 7).

### Artifacts Produced
* [docs/architecture.md](docs/architecture.md) — C4 topology, Hexagonal module boundaries, BigQuery Property Graph & operational schema, deterministic formulas, and ADRs (`ADR-001`–`ADR-005`).
* [docs/implementation_plan.md](docs/implementation_plan.md) — Phased implementation blueprint across Phases 0–7.

---

## Phase 0: Repo Foundation, BigQuery DDLs & Olist GCP Pipeline

### Steps Taken
1. **Repository & Config Setup**:
   * Created [.gitignore](.gitignore) to exclude `.venv/`, `.env`, `node_modules/`, and large `Dataset/*.csv` files (up to 61.2 MB).
   * Added [config/.env.example](config/.env.example), local `.env`, [backend/pyproject.toml](backend/pyproject.toml), and governance/rule configs: [catalog_governance.yaml](config/catalog_governance.yaml), [dq_rules.yaml](config/dq_rules.yaml), [policies.yaml](config/policies.yaml), and [sla_targets.yaml](config/sla_targets.yaml).
   * Installed Python 3.12 dependencies (`fastapi`, `google-adk`, `google-genai`, `google-cloud-bigquery`, `google-cloud-storage`, `google-cloud-dataplex`, `google-cloud-datacatalog-lineage`, `google-cloud-pubsub`, `pytest`, `ruff`) into `.venv`.
2. **BigQuery Operational & Graph Schema**:
   * Created [infra/bigquery/ddl_connectedops_ops.sql](infra/bigquery/ddl_connectedops_ops.sql) defining 4 schemas (`olist_raw`, `olist_curated`, `olist_products`, `connectedops_ops`), 13 partitioned/clustered tables, and `connectedops_ops.connectedops_graph` (`CREATE OR REPLACE PROPERTY GRAPH`).
   * Created [infra/bigquery/reset_sandbox.py](infra/bigquery/reset_sandbox.py) for idempotent `--bootstrap`, `--reset-ops`, `--reset-all`, and `--dry-run`.
3. **Olist Ingestion & Medallion ELT**:
   * Built [pipelines/olist/schemas.py](pipelines/olist/schemas.py) and [pipelines/olist/ingest_to_gcs_bq.py](pipelines/olist/ingest_to_gcs_bq.py) with SHA-256 deduplicated GCS uploads (`gs://connectedops-55cb9692-lakehouse/raw/olist/v1/`) and explicit BigQuery `LoadJobConfig` schemas.
   * Built 7 BigQuery SQL transforms in [pipelines/olist/sql/](pipelines/olist/sql/), [pipelines/olist/elt_runner.py](pipelines/olist/elt_runner.py) (enforcing `maximum_bytes_billed` and stamping `correlation_id` labels), and [pipelines/olist/scenarios.py](pipelines/olist/scenarios.py) (`--seed-history`).

### Errors Faced & How We Solved Them
1. **Old/Deleted GCP Project in Default `gcloud` Config**:
   * *Symptom*: Initial `bq ls` failed with `Project 'projects/investigation-assistant-dee' not found or deleted.`
   * *Fix*: Created dedicated project `project-55cb9692-1b4c-426d-bd2`, switched `gcloud` active account/project, and enabled all required APIs (`bigquery`, `storage`, `dataplex`, `datalineage`, `aiplatform`, `pubsub`, `logging`, `monitoring`).
2. **UTF-8 BOM (`\ufeff`) in `product_category_name_translation.csv`**:
   * *Symptom*: `test_all_nine_olist_csv_headers_match_bq_schemas` failed asserting header equality (`'\ufeffproduct_category_name' != 'product_category_name'`).
   * *Fix*: Updated CSV header verification to read with `encoding="utf-8-sig"`, while BigQuery loads cleanly via `skip_leading_rows=1` + explicit schema.
3. **Olist Source CSV Spelling & Quoted Newlines**:
   * *Symptom / Risk*: `olist_products_dataset.csv` spells columns `product_name_lenght` and `product_description_lenght`; `olist_order_reviews_dataset.csv` has multi-line quoted text in `review_comment_message`.
   * *Fix*: Preserved exact source column names in `olist_raw.products` and normalized them in `04_curated_product_catalog.sql`; enabled `allow_quoted_newlines=True` on `order_reviews` BigQuery load.
4. **Missing Application Default Credentials (`DefaultCredentialsError`)**:
   * *Symptom*: `reset_sandbox.py --bootstrap` failed with `Your default credentials were not found` after switching `gcloud` accounts (`application_default_credentials.json` did not exist).
   * *Fix*: Ran `gcloud auth application-default login` and `gcloud auth application-default set-quota-project project-55cb9692-1b4c-426d-bd2`.

### Verification & Outputs
* **Lint & Unit Tests**: `ruff check pipelines infra tests` passed; `pytest -c backend/pyproject.toml tests/unit/test_phase0_pipeline.py -v` passed (`3/3`).
* **Live GCP Execution**:
  * `reset_sandbox.py --bootstrap`: Created `gs://connectedops-55cb9692-lakehouse` (`us-central1`) and applied `18/18` BigQuery DDLs.
  * `ingest_to_gcs_bq.py`: Loaded all 9 `olist_raw` tables (`1,000,163` geolocation, `112,650` order_items, `103,886` payments, `99,441` orders/customers, `99,224` reviews, `32,951` products, `3,095` sellers, `71` translations).
  * `elt_runner.py --stage all`: Executed all 7 Medallion stages (`customer360`: `96,096` rows with hashed `customer_key_hash`; `commercial_analytics`: `11,824` rows; `delivery_sla_mart`: `3,776` rows; total `240 MiB` billed).
  * `scenarios.py --seed-history`: Seeded `35` historical baseline rows into `connectedops_ops.pipeline_executions`.
* **GitHub**: Committed 32 files (`3ebb74a`) and pushed to `origin/main`.
