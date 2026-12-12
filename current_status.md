# ConnectedOps — Current Project Status

**Last Updated:** 2026-12-08  
**Active GCP Project:** `project-55cb9692-1b4c-426d-bd2` (Region: `us-central1`)  
**GitHub Remote:** `https://github.com/Deepakdee8/Data-reliability-and-Intelligence-Platform.git`

---

## Overall Phase Progress

| Phase | Scope | Status | Verification |
| :--- | :--- | :--- | :--- |
| **Phase 0** | Repo Foundation, Config, BigQuery DDLs/Property Graph, Olist GCS/BQ Ingestion & Medallion ELT | **Completed & Live GCP Verified** | `ruff` + `3/3` unit tests + live GCS/BigQuery ingestion (`9` tables), Medallion ELT (`7` stages, `240 MiB` billed), `35` seeded history rows |
| **Phase 1** | Hexagonal Core + `DO-03` Dataplex/Lineage Sync & Bounded Knowledge Graph + React Portal Shell (GCP Console Light Theme) | **Completed & Live GCP Verified** | `ruff` + `9/9` unit tests + `1/1` live GCP `DO-03` integration (`16` Dataplex tables, `24` Data Lineage links, `GRAPH_TABLE`) + `frontend` `typecheck` & `vite build` |
| **Phase 1.5** | Knowledge Catalog, Data Lineage & BigQuery Graph Hardening (Doc-Driven Audit) | **Completed & Live GCP Verified** | `ruff` + `11/11` unit tests + `1/1` live GCP (`85.72s`: scoped search, `contacts` aspect, `gcs:` `CloudResource`, `batch_search_link_processes`, stale-edge protection, GQL `ANY SHORTEST`) + `frontend` build |
| **Phase 2** | `DO-01` Pipeline Failure Investigation (`InvestigationAgent` + `CitationGuard` + Timeline UI) | **Next** | — |
| **Phase 3** | `DO-02` Data Quality Impact Intelligence (DQ Runner + Business Impact Ranker + UI) | Pending | — |
| **Phase 4** | `DO-04` Evidence-Based Recovery Recommendation, L3 Approval, Local Action Adapter & Learning | Pending | — |
| **Phase 5** | `DO-05` Proactive Data Freshness & SLA Risk Engine + UI | Pending | — |
| **Phase 6** | `DO-06` Data Change Impact & Release Risk Gate + UI | Pending | — |
| **Phase 7** | Cloud Run, Cloud Workflows, Pub/Sub + Eventarc, IAP/OIDC Deployment | Pending | — |

---

## Implemented & Verified in Phase 1

* **Hexagonal Backend & LLD Patterns (`backend/src/connectedops/`)**:
  * **Domain & Ports**: [domain/enums.py](backend/src/connectedops/domain/enums.py), [domain/graph.py](backend/src/connectedops/domain/graph.py), [domain/signals.py](backend/src/connectedops/domain/signals.py), [ports/repositories.py](backend/src/connectedops/ports/repositories.py)
  * **Core**: [core/settings.py](backend/src/connectedops/core/settings.py) (Singleton `@lru_cache`), [core/auth.py](backend/src/connectedops/core/auth.py) (Strategy `LocalHeaderAuthStrategy` / `IapJwtAuthStrategy` + RBAC), [core/redactor.py](backend/src/connectedops/core/redactor.py), [core/logging.py](backend/src/connectedops/core/logging.py), [core/exceptions.py](backend/src/connectedops/core/exceptions.py)
  * **Adapters**: [adapters/bigquery_client.py](backend/src/connectedops/adapters/bigquery_client.py) (Facade with `maximum_bytes_billed` & labels), [adapters/bigquery_graph_repo.py](backend/src/connectedops/adapters/bigquery_graph_repo.py) (Repository with `MERGE`, cycle-safe CTE traversal, `GRAPH_TABLE` check), [adapters/dataplex_adapter.py](backend/src/connectedops/adapters/dataplex_adapter.py), [adapters/lineage_adapter.py](backend/src/connectedops/adapters/lineage_adapter.py), [adapters/event_bus.py](backend/src/connectedops/adapters/event_bus.py) (Observer / PubSub Factory)
  * **Services & API**: [services/graph_service.py](backend/src/connectedops/services/graph_service.py) (`KnowledgeGraphBuilder` + `GraphService`), [api/container.py](backend/src/connectedops/api/container.py) (Composition Root), [api/middleware.py](backend/src/connectedops/api/middleware.py), [api/routers/health.py](backend/src/connectedops/api/routers/health.py), [api/routers/graph.py](backend/src/connectedops/api/routers/graph.py), [api/main.py](backend/src/connectedops/api/main.py)
* **Portal UI (`frontend/` — GCP Console Light Theme)**:
  * Vite + React 18 + TypeScript + Tailwind v4 + `@xyflow/react`
  * [AppShell.tsx](frontend/src/components/AppShell.tsx) (Top app bar + Role Switcher + Left Drawer), [LineageCanvas.tsx](frontend/src/components/LineageCanvas.tsx), [OverviewPage.tsx](frontend/src/pages/OverviewPage.tsx), [LineagePage.tsx](frontend/src/pages/LineagePage.tsx), [ProvenanceBadge.tsx](frontend/src/components/ProvenanceBadge.tsx)

---

## Next Up — Phase 2 (`DO-01`)

1. Implement operational signal normalization & ingestion (`PipelineExecution`, `Alert`, `Event`, `LogEvidence`, `Change`, `Incident`, `DataQualityResult`).
2. Implement deterministic window-based correlation engine separating `observed_facts`, `deterministic_correlations`, and `ROOT_CAUSE_NOT_ESTABLISHED` / `DEGRADED_EVIDENCE` modes.
3. Implement Google ADK `InvestigationAgent` (`gemini-2.5-pro`) + deterministic `CitationGuard`.
4. Add `DO-01` API endpoints, Investigation Timeline UI view, and Customer360 failure scenario (`scenarios.py --scenario do01-schema-failure`).
