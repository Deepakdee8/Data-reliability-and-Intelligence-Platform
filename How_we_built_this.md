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

---

## Phase 1: Hexagonal Core, `DO-03` Knowledge Graph & React Portal UI

### Steps Taken & LLD Patterns Applied
1. **Domain, Ports & Core Infrastructure**:
   * **Hexagonal Ports & Adapters**: Defined `typing.Protocol` interfaces in [ports/repositories.py](backend/src/connectedops/ports/repositories.py) (`GraphRepository`, `CatalogSource`, `LineageSource`, `EventDispatcher`) decoupled from `domain/` models.
   * **Singleton Settings**: [core/settings.py](backend/src/connectedops/core/settings.py) uses `@lru_cache` around Pydantic `BaseSettings`.
   * **Strategy Pattern (Auth/RBAC)**: [core/auth.py](backend/src/connectedops/core/auth.py) defines `AuthStrategy` (`LocalHeaderAuthStrategy` for local UI role switching, `IapJwtAuthStrategy` failing closed until Cloud Run Phase 7) plus `require_roles(...)`.
   * **Sanitizer & Correlation Middleware**: [core/redactor.py](backend/src/connectedops/core/redactor.py) and [core/logging.py](backend/src/connectedops/core/logging.py) scrub tokens/keys/PII before JSON logging; [api/middleware.py](backend/src/connectedops/api/middleware.py) propagates `X-Correlation-ID`.
2. **GCP Adapters & Observer Event Bus**:
   * **Facade Pattern**: [adapters/bigquery_client.py](backend/src/connectedops/adapters/bigquery_client.py) enforces `maximum_bytes_billed` and `correlation_id` labels on every BigQuery query.
   * **Adapter Pattern**: [adapters/dataplex_adapter.py](backend/src/connectedops/adapters/dataplex_adapter.py) (`CatalogServiceClient.search_entries`) and [adapters/lineage_adapter.py](backend/src/connectedops/adapters/lineage_adapter.py) (`LineageClient.search_links`) translate live GCP responses into `CanonicalNode` / `CanonicalEdge` and raise `AdapterDegradedError` on failures.
   * **Repository Pattern**: [adapters/bigquery_graph_repo.py](backend/src/connectedops/adapters/bigquery_graph_repo.py) implements idempotent JSON-`UNNEST` `MERGE` upserts (`AC6`), bounded cycle-safe `WITH RECURSIVE` path traversal (`NOT ... IN UNNEST(visited_nodes)`, `AC1`–`AC5`), and `GRAPH_TABLE` verification over `connectedops_ops.connectedops_graph`.
   * **Observer & Factory Pattern**: [adapters/event_bus.py](backend/src/connectedops/adapters/event_bus.py) implements `InAppEventDispatcher` + `PubSubEventDispatcher`.
3. **Builder, Service & Composition Root**:
   * **Builder Pattern**: [services/graph_service.py](backend/src/connectedops/services/graph_service.py) (`KnowledgeGraphBuilder`) merges Dataplex, Data Lineage, and `config/catalog_governance.yaml`, emitting `KnowledgeQualityIssue` defects (`MISSING_OWNER`, `MISSING_CRITICALITY`, `AMBIGUOUS_NAME`, `DANGLING_EDGE`) rather than guessing (`AC7`).
   * **Composition Root**: [api/container.py](backend/src/connectedops/api/container.py) wires adapters -> services -> FastAPI routers (`/api/v1/health`, `/api/v1/graph/sync`, `/nodes`, `/node`, `/traverse`, `/quality-issues`).
4. **Portal UI (`frontend/` — GCP Console Light Theme)**:
   * Built Vite + React 18 + TypeScript + Tailwind v4 + `@xyflow/react` SPA styled with GCP Console Light Theme (`#F8F9FA` canvas, `#FFFFFF` cards, `#1A73E8` primary, `#DADCE0` hairlines, `#E8F0FE` active nav).
   * Implemented `AppShell` (Role Switcher), `OverviewPage`, `LineagePage` (`DO-03`), custom `AssetNodeCard` DAG in `LineageCanvas`, `ProvenanceBadge`, and placeholder views for `DO-01`, `DO-02`, `DO-04`, `DO-05`, `DO-06`.

### Errors Faced & How We Solved Them
1. **Data Lineage SDK Module Path (`ModuleNotFoundError: google.cloud.datacatalog`)**:
   * *Symptom*: `from google.cloud.datacatalog import lineage_v1` failed in `.venv`.
   * *Fix*: Inspected `.venv` package modules and updated import to `from google.cloud import datacatalog_lineage_v1` (`google-cloud-datacatalog-lineage==0.7.1`) and verified `SearchLinksRequest` + `EntityReference` fields.
2. **`SecretRedactor` Key Regex Boundary**:
   * *Symptom*: `test_secret_redactor_scrubs_tokens_keys_and_pii` failed on a 38-char test `AIza...` string because `{35}` was too strict and `key=` wasn't matched.
   * *Fix*: Updated regex to `AIza[0-9A-Za-z\-_]{30,45}` and expanded key-value scrubbing pattern (`password|secret|token|api_key|access_key`).
3. **Buffered Output During Live Integration Run**:
   * *Symptom*: Running unit + live GCP integration + `npm install` in one unbuffered-less shell call exceeded 180s without visible progress.
   * *Fix*: Probed `DataplexCatalogAdapter` (`16` tables in `15.18s`) and `DataLineageAdapter` (`24` links in `11.65s`) individually, then ran `pytest -s --log-cli-level=INFO` (`68.49s` total) and `frontend/` build separately.

### Verification & Outputs
* **Lint**: `ruff check --config backend/pyproject.toml backend pipelines infra tests` — all checks passed.
* **Offline Unit Tests**: `pytest -c backend/pyproject.toml tests/unit -v` — `9/9 passed` (including AST check verifying zero LLM imports in `domain`, `ports`, `services`; cycle safety; diamond alternate paths; KQI detection; degraded Dataplex/Lineage fallback; RBAC `Viewer` 403).
* **Live GCP Integration (`project-55cb9692-1b4c-426d-bd2`)**: `pytest -c backend/pyproject.toml tests/integration/test_phase1_gcp_graph.py -m integration -s -v` — `1/1 passed` (`68.49s`), verifying idempotent repeat `POST /api/v1/graph/sync`, `customer360` downstream traversal to `service://commercial_analytics`, upstream traversal to `olist_raw.customers`, and `GRAPH_TABLE` query on `connectedops_ops.connectedops_graph`.
* **Frontend Build**: `npm run typecheck` (`tsc --noEmit`) and `npm run build` (`vite build`) passed with 0 errors (`dist/` built in `7.87s`).

---

## Phase 1.5: Knowledge Catalog, Data Lineage & BigQuery Graph Hardening

### Why We Did This
After installing the `google-developer-knowledge` MCP server, we audited Phase 1 against the latest official Google Cloud **Knowledge Catalog**, **Data Lineage API**, and **BigQuery Graph (GQL)** documentation and closed 6 architectural/API gaps before starting Phase 2.

### Steps Taken
1. **Knowledge Catalog (`dataplex_adapter.py`)**:
   * Fixed `SearchEntriesRequest` to include `scope=f"projects/{project}"` and valid search syntax `query="system=bigquery AND (type=table OR type=view)"` (removing invalid `projectid=` equality qualifier) with explicit RPC `timeout=15.0`.
   * Added optional `get_entry(..., view=EntryView.CUSTOM)` aspect enrichment reading `dataplex-types.global.contacts` to extract owners/stewards directly from Knowledge Catalog.
2. **Data Lineage (`lineage_adapter.py`)**:
   * Replaced the hardcoded 7-table list with dynamically discovered BigQuery FQNs from Knowledge Catalog (`metadata_json["bq_fqn"]`), keeping defaults only as degraded fallback.
   * Added `gcs:<bucket>` FQN parsing (`parse_lineage_fqn`) so BigQuery GCS load links materialize `resource://gcs/{bucket}` `CloudResource` nodes upstream of `olist_raw.*`.
   * Added `batch_search_link_processes` resolution (stored in `kg_edges.metadata_json.lineage_processes`) and `emit_openlineage_run_event` (`process_open_lineage_run_event`) helper for future `DO-01` failed/Python ELT runs.
   * Added bounded retry/backoff on transient `503 ServiceUnavailable` / `DeadlineExceeded`.
3. **BigQuery Knowledge Graph (`ddl_connectedops_ops.sql`, `bigquery_graph_repo.py`, `graph_service.py`)**:
   * Evolved `kg_edges` (`metadata_json JSON`) and `knowledge_quality_issues` (`is_resolved BOOL`, `resolved_at TIMESTAMP`) via idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` statements.
   * Added **source-scoped stale-edge deactivation** (`is_active = FALSE, effective_to = CURRENT_TIMESTAMP()`) and automatic KQI resolution when defects are fixed.
   * Added native BigQuery GQL quantified path reachability (`traverse_shortest_paths_gql` using `GRAPH_TABLE(... MATCH ANY SHORTEST ... ->{1, N})`) alongside cycle-safe `WITH RECURSIVE` full path enumeration.

### Errors Faced & How We Solved Them
1. **Transient Data Lineage `503` + Stale-Edge Wipeout Risk**:
   * *Symptom*: During live GCP verification, Data Lineage API threw a transient `503 The service is currently unavailable.` on the second sync, causing `sync2` to drop from `30` to `29` nodes—and a global `NOT edge_id IN UNNEST(@active_ids)` cleanup would have wrongly deactivated prior `gcp_data_lineage` edges during that outage!
   * *Fix*: Scoped stale-edge deactivation strictly to healthy `authoritative_sources` (`gcp_data_lineage` is excluded if `"data_lineage" in degraded_sources`) and added 3-attempt exponential backoff on `ServiceUnavailable` / `DeadlineExceeded` in `DataLineageAdapter`.

### Verification & Outputs
* **Lint**: `ruff check --config backend/pyproject.toml backend pipelines infra tests` — all checks passed.
* **Offline Unit Tests**: `11/11 passed` (`2.20s`), including `test_degraded_lineage_preserves_prior_active_lineage_edges` and `test_gcs_lineage_parsing_and_contacts_aspect_extraction`.
* **Live GCP Integration**: `reset_sandbox.py --bootstrap` (`20/20` DDL statements applied) + `test_phase1_gcp_graph.py` (`1 passed` in `85.72s`), confirming `resource://gcs/connectedops-55cb9692-lakehouse` upstream of `customer360` (`73` upstream path rows) and `GRAPH_TABLE ... MATCH ANY SHORTEST` (`4` shortest downstream targets reaching `service://commercial_analytics`).
* **Frontend Build**: `npm run typecheck` and `npm run build` passed (`18.96s`).
