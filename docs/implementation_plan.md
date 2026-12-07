# ConnectedOps — Enterprise Implementation Plan

## Goal Description

Build the **ConnectedOps Data Reliability and Intelligence Platform** from scratch in this repository to satisfy all six DataOps capabilities (`DO-01` through `DO-06`) defined in [PRD-ConnectedOps Data Reliability and Inteligence Platform.md](../PRD-ConnectedOps%20Data%20Reliability%20and%20Inteligence%20Platform.md), aligned with the target architecture in [architecture.md](architecture.md).

Because no foundational ConnectedOps codebase currently exists in the workspace, this plan delivers:
1. A **real Google Cloud Medallion + Data Product ELT pipeline** over the 9 Olist E-Commerce CSV files in `Dataset/` (`GCS -> BigQuery olist_raw -> olist_curated -> olist_products`).
2. A **Hexagonal Python + FastAPI control plane** running locally against live GCP services (`BigQuery`, `GCS`, `Dataplex`, `Data Lineage API`, `Vertex AI gemini-2.5-pro` via Google ADK, `Pub/Sub`), preserving strict neuro-symbolic separation.
3. A **Vite + React + TypeScript + Tailwind + React Flow Portal UI** (GCP Console Light Theme) covering interactive lineage/blast-radius exploration, investigation timelines, DQ impact, L3 approval workflows, proactive SLA risk, and preventive change gates.
4. A **Phase 7 Cloud Run / Cloud Workflows / Eventarc deployment blueprint** executed only after full local end-to-end verification passes.

---

## Decisions & Confirmed Baseline

* **Single-Region Co-location**: `us-central1` for BigQuery datasets (`olist_raw`, `olist_curated`, `olist_products`, `connectedops_ops`), GCS bucket, Dataplex, Data Lineage API, and Vertex AI (`gemini-2.5-pro`).
* **Customer PII Protection**: `olist_products.customer360` uses a deterministic `TO_HEX(SHA256(...))` `customer_key_hash` instead of raw `customer_unique_id` or `customer_zip_code_prefix`.
* **Olist CSV Schema Quirks Handled**:
  * `olist_products_dataset.csv`: `product_name_lenght` / `product_description_lenght` preserved in `olist_raw.products`, normalized in `olist_curated.product_catalog`.
  * `olist_order_reviews_dataset.csv`: `allow_quoted_newlines=True` enabled on BigQuery load.
  * `product_category_name_translation.csv`: UTF-8 BOM handled cleanly.
* **Local RBAC & Cost Guardrails**: `AUTH_MODE=local_header` locally (`AUTH_MODE=iap_jwt` on Cloud Run); all BigQuery jobs enforce `maximum_bytes_billed`.

---

## Proposed Changes (Phases 0–7)

### Phase 0 — Repository Foundation, Configuration & Real Olist GCP Pipeline
* `docs/architecture.md` & `docs/implementation_plan.md`
* `config/.env.example`, `config/catalog_governance.yaml`, `config/dq_rules.yaml`, `config/policies.yaml`, `config/sla_targets.yaml`
* `backend/pyproject.toml`
* `infra/bigquery/ddl_connectedops_ops.sql` (13 partitioned/clustered tables + `connectedops_graph` Property Graph)
* `infra/bigquery/reset_sandbox.py`
* `pipelines/olist/schemas.py`, `config.py`, `ingest_to_gcs_bq.py`, `sql/01..07_*.sql`, `elt_runner.py`, `scenarios.py`

### Phase 1 — Core Platform Contracts & `DO-03` Data Lineage and Blast Radius Intelligence
* `backend/src/connectedops/domain/` (`enums.py`, `graph.py`, `signals.py`, `investigation.py`, `dq.py`, `decision.py`, `sla.py`, `change.py`)
* `backend/src/connectedops/ports/` (`repositories.py`, `integrations.py`, `reasoning.py`)
* `backend/src/connectedops/core/` (`settings.py`, `redactor.py`, `auth.py`, `logging.py`)
* `backend/src/connectedops/adapters/` (`bigquery_client.py`, `gcs_store.py`, `event_bus.py`, `dataplex_adapter.py`, `lineage_adapter.py`)
* `backend/src/connectedops/services/graph_service.py` (idempotent `MERGE`, cycle-safe bounded recursive traversal + `GRAPH_TABLE` verification, `knowledge_quality_issues`)
* `backend/src/connectedops/api/routers/graph.py`

### Phase 2 — `DO-01` Intelligent Pipeline Failure Investigation
* `backend/src/connectedops/services/investigation_service.py` (configurable window correlation, temporal proximity vs. causation separation, `DEGRADED_EVIDENCE`, `ROOT_CAUSE_NOT_ESTABLISHED`)
* `backend/src/connectedops/agents/citation_guard.py` & `investigation_agent.py` (Google ADK + `gemini-2.5-pro`)
* `backend/src/connectedops/api/routers/investigations.py`

### Phase 3 — `DO-02` Data Quality Impact Intelligence
* `pipelines/olist/dq_runner.py` (freshness, completeness, validity, uniqueness, referential integrity, volume anomaly)
* `backend/src/connectedops/services/dq_impact_service.py` (downstream graph traversal, `CONFIRMED_IMPACT` vs. `POSSIBLE_IMPACT`, reproducible `ImpactScore`)
* `backend/src/connectedops/api/routers/dq.py`

### Phase 4 — `DO-04` Evidence-Based Recovery Recommendation & Learning
* `runbooks/*.md` (`ACTIVE` and `DEPRECATED` versioned runbooks synced to GCS + BigQuery)
* `backend/src/connectedops/adapters/runbook_store.py` & `action_adapter.py` (`LocalActionAdapter` with `CloudWorkflowsPayload` contract)
* `backend/src/connectedops/services/decision_service.py` (policy allow-list gate, immutable GCS evidence snapshot, L3 approval gate, mandatory post-action verification, `learned_cases` persistence)
* `backend/src/connectedops/agents/recovery_agent.py` & `api/routers/decisions.py`

### Phase 5 — `DO-05` Proactive Data Freshness & SLA Risk
* `backend/src/connectedops/services/sla_risk_service.py` (30-day P50/P95 baselines + `DO-03` remaining chain + recovery buffer -> `LOW | MEDIUM | HIGH | UNAVAILABLE`)
* `backend/src/connectedops/api/routers/sla_and_changes.py` (SLA routes)

### Phase 6 — `DO-06` Data Change Impact & Release Risk
* `backend/src/connectedops/services/change_risk_service.py` (deterministic schema/pipeline diff, `DO-03` consumers, `PROCEED | PROCEED_WITH_CONTROLS | HOLD | BLOCK`, post-deploy verification & `predicted_vs_actual`)
* `backend/src/connectedops/agents/change_explainer_agent.py` & `api/routers/sla_and_changes.py` (Change routes)

### Phase 7 — Portal UI (`frontend/`) & Cloud Deployment Blueprint (`infra/terraform/`)
* `frontend/` (Vite + React + TypeScript + Tailwind + `@xyflow/react`, GCP Console Light Theme)
* `infra/terraform/`, `backend/Dockerfile`, `frontend/Dockerfile`, Cloud Workflows YAML

---

## Verification Plan

### Automated Tests
1. **Offline Unit Suite**: `.\.venv\Scripts\python.exe -m pytest -c backend/pyproject.toml tests/unit -v`
2. **Live GCP Integration Suite**: `.\.venv\Scripts\python.exe -m pytest -c backend/pyproject.toml tests/integration -m integration -v`
3. **Frontend Build & Checks**: `Set-Location frontend; npm ci; npm run typecheck; npm run test; npm run build`

### Manual Verification (Clean-State Demo Walkthrough)
Walk through `reset_sandbox.py`, Olist ingestion + ELT, and all six PRD demos (`DO-01` through `DO-06`) end-to-end in the Portal UI.
