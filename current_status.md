# ConnectedOps — Current Project Status

**Last Updated:** 2026-12-08  
**Active GCP Project:** `project-55cb9692-1b4c-426d-bd2` (Region: `us-central1`)  
**GitHub Remote:** `https://github.com/Deepakdee8/Data-reliability-and-Intelligence-Platform.git`

---

## Overall Phase Progress

| Phase | Scope | Status | Verification |
| :--- | :--- | :--- | :--- |
| **Phase 0** | Repo Foundation, Config, BigQuery DDLs/Property Graph, Olist GCS/BQ Ingestion & Medallion ELT | **Completed & Live GCP Verified** | `ruff` + `3/3` unit tests + live GCS/BigQuery ingestion (`9` tables), Medallion ELT (`7` stages, `240 MiB` billed), `35` seeded history rows |
| **Phase 1** | Foundation Core + `DO-03` Data Lineage, Dataplex Sync & Bounded Knowledge Graph + UI Shell | **Next** | — |
| **Phase 2** | `DO-01` Pipeline Failure Investigation (`InvestigationAgent` + `CitationGuard` + Timeline UI) | Pending | — |
| **Phase 3** | `DO-02` Data Quality Impact Intelligence (DQ Runner + Business Impact Ranker + UI) | Pending | — |
| **Phase 4** | `DO-04` Evidence-Based Recovery Recommendation, L3 Approval, Local Action Adapter & Learning | Pending | — |
| **Phase 5** | `DO-05` Proactive Data Freshness & SLA Risk Engine + UI | Pending | — |
| **Phase 6** | `DO-06` Data Change Impact & Release Risk Gate + UI | Pending | — |
| **Phase 7** | Cloud Run, Cloud Workflows, Pub/Sub + Eventarc, IAP/OIDC Deployment | Pending | — |

---

## Implemented & Verified in Phase 0

* **Architecture, Plan & Governance Baselines**:
  * [docs/architecture.md](docs/architecture.md) & [docs/implementation_plan.md](docs/implementation_plan.md)
  * [config/.env.example](config/.env.example) & local `.env` (gitignored)
  * [config/catalog_governance.yaml](config/catalog_governance.yaml), [config/dq_rules.yaml](config/dq_rules.yaml), [config/policies.yaml](config/policies.yaml), [config/sla_targets.yaml](config/sla_targets.yaml)
  * [.gitignore](.gitignore) (excludes `.venv/`, `.env`, large `Dataset/*.csv` files, `node_modules/`)
* **Live GCP Resources Provisioned (`us-central1`)**:
  * GCS Bucket: `gs://connectedops-55cb9692-lakehouse`
  * BigQuery Operational Schema: `connectedops_ops` (`13` tables + `connectedops_graph` Property Graph)
  * `olist_raw` (`9` tables): `customers` (99,441), `geolocation` (1,000,163), `orders` (99,441), `order_items` (112,650), `order_payments` (103,886), `order_reviews` (99,224), `products` (32,951), `sellers` (3,095), `category_translation` (71)
  * `olist_curated` (`4` tables): `customer_master` (96,096), `order_facts` (99,441), `seller_performance` (3,095), `product_catalog` (32,951)
  * `olist_products` (`3` tables): `customer360` (96,096, hashed `customer_key_hash`), `commercial_analytics` (11,824), `delivery_sla_mart` (3,776)
  * Historical Baselines: `35` seeded records in `connectedops_ops.pipeline_executions`

---

## Next Up — Phase 1

1. Implement Hexagonal Core (`domain/`, `ports/`, `core/settings.py`, `core/auth.py`, `core/redactor.py`, `adapters/bigquery_client.py`, `adapters/event_bus.py`).
2. Implement **DO-03** (`DataplexAdapter`, `LineageAdapter`, `GraphService` with bounded cycle-safe traversal + `knowledge_quality_issues`, and `/api/v1/graph/*` endpoints).
3. Scaffold **Portal UI** (`frontend/` — Vite + React + TypeScript + Tailwind + `@xyflow/react`) in **GCP Console Light Theme** with Role Switcher and Interactive Lineage Explorer.
