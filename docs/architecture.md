# ConnectedOps — Data Reliability & Intelligence Platform Architecture

**Document Status:** Baseline v1.1 (Approved Design)  
**Target Platform:** Google Cloud Platform — Single-Region `us-central1` (Local-First Execution against Live GCP Services -> Cloud Run / Workflows / Eventarc Deployment)  
**UI Theme Standard:** Google Cloud Console Light Theme (`#FFFFFF` / `#F8F9FA` surfaces, `#1A73E8` primary, `#DADCE0` hairlines, `#202124` / `#5F6368` ink)  
**Source PRD:** [PRD-ConnectedOps Data Reliability and Inteligence Platform.md](../PRD-ConnectedOps%20Data%20Reliability%20and%20Inteligence%20Platform.md)

---

## 1. Architectural Vision & Non-Negotiable Invariants

ConnectedOps is an **L0–L3 Data Reliability & Intelligence Control Plane** layered *above* existing GCP data, orchestration, catalog, CI/CD, and monitoring systems of record. It automates evidence gathering, dependency reasoning, root-cause synthesis, risk scoring, and governed recovery workflows without ever replacing systems of record or permitting unbounded L4/L5 autonomous execution.

### 1.1 Five Hard Architectural Invariants

| ID | Invariant | Enforcement Mechanism |
| :--- | :--- | :--- |
| **INV-01** | **Neuro-Symbolic Boundary** | Deterministic Python services + BigQuery SQL execute all graph traversals, signal correlations, DQ impact rankings, SLA math, breaking-change checks, and policy evaluations. Vertex AI / Google ADK (`gemini-2.5-pro`) receives *only* tool-retrieved deterministic outputs to synthesize explanations and rank policy-approved options. |
| **INV-02** | **Provenance-First Data Model** | Every operational claim, graph edge, RCA hypothesis, recommendation, and decision requires `source_system`, `source_ref`, `canonical_entity_id`, `observed_at`, `correlation_id`, and `evidence_uri`. |
| **INV-03** | **Post-Generation Citation Verification** | A deterministic `CitationGuard` validates every LLM output before persistence or UI rendering: any cited `node_id`, `signal_id`, `runbook_id@version`, or `case_id` not present in the session's retrieved tool envelope causes rejection/sanitization and fallback to deterministic summary. |
| **INV-04** | **Degraded-Mode & Unknown Honesty** | Missing catalog ownership, missing SLA deadlines, connector timeouts, or conflicting signals never fall back to LLM guessing. They emit explicit `UNAVAILABLE`, `DEGRADED_EVIDENCE`, or `ROOT_CAUSE_NOT_ESTABLISHED` states plus `knowledge_quality_issues` defects. |
| **INV-05** | **Fail-Closed L3 Governance Gate** | No state-mutating action can execute without an immutable `DecisionRecord` backed by `policy_check_result = PASS`, an authorized human `approver_id` + `approver_role`, and a content-hashed `evidence_snapshot_uri`. Unknown policies default to `HOLD`/`BLOCK`. |

### 1.2 Service-Level Objectives (SLOs) & Free-Trial Cost Guardrails

* **Single-Region Co-location (`us-central1`)**: BigQuery datasets (`olist_raw`, `olist_curated`, `olist_products`, `connectedops_ops`), Cloud Storage buckets, Dataplex, Data Lineage API, and Vertex AI run in `us-central1` to eliminate cross-region egress and keep Free Trial ($300 credit) usage predictable.
* **BigQuery Cost Guardrail**: Every BigQuery query job sets `maximum_bytes_billed` (default 1 GB interactive, 10 GB ELT) and stamps job labels (`correlation_id`, `component`, `story`) for cost observability.
* **Graph Traversal Latency (`DO-03`)**: P95 <= 1.5s for depth <= 5 bounded queries; hard caps `max_depth <= 8`, `max_visited_nodes <= 500`.
* **Idempotency**: Graph sync (`MERGE`), DQ ingestion (`idempotency_key`), SLA risk alerts (`risk_dedup_key`), and action dispatch (`decision_id`) are strictly idempotent.

---

## 2. System Context & Container Architecture

### 2.1 C4 Container View (Local-First Parity with GCP Target)

```mermaid
flowchart TD
    subgraph External["Systems of Record & Olist Data Platform"]
        CSV["Local Dataset/*.csv (9 Olist Files)"]
        ELT["Olist Python ELT & DQ Runner"]
        BQData["BigQuery Medallion: olist_raw -> olist_curated -> olist_products"]
        Dataplex["Dataplex Universal Catalog & Data Lineage API"]
        Vertex["Vertex AI (gemini-2.5-pro) via Google ADK"]
    end

    subgraph Runtime["ConnectedOps Control Plane (Local FastAPI / Target Cloud Run)"]
        API["FastAPI Gateway (AuthContext, CorrelationID, SecretRedactor)"]
        Bus["EventDispatcher Port (In-App + HTTP Webhook / Pub/Sub Pull -> Eventarc)"]

        subgraph Deterministic["Deterministic Core Services (Zero LLM Imports)"]
            GraphSvc["DO-03: Graph & Context Service"]
            InvSvc["DO-01: Signal Normalizer & Correlator"]
            DQSvc["DO-02: DQ Evaluator & Impact Ranker"]
            DecSvc["DO-04: Policy Engine, Decision Gate & Verifier"]
            SLASvc["DO-05: Freshness & SLA Risk Calculator"]
            ChgSvc["DO-06: Schema/Config Diff & Release Gate"]
        end

        subgraph Reasoning["Neuro-Symbolic Reasoning Layer"]
            ADK["Google ADK Orchestrator (InvestigationAgent, RecoveryAdvisor, ChangeExplainer)"]
            Guard["Deterministic CitationGuard & Schema Validator"]
        end

        ActionPort["ActionExecutor Port (LocalActionAdapter -> CloudWorkflowsAdapter)"]
        RunbookPort["RunbookRetriever Port (GCS+BQ Store -> Vertex AI Search Toggle)"]
    end

    subgraph Persistence["ConnectedOps Persistence (GCP us-central1)"]
        BQOps["BigQuery: connectedops_ops + connectedops_graph (Property Graph)"]
        GCSOps["GCS: Raw Olist Landing, Immutable Evidence Snapshots, Versioned Runbooks"]
    end

    subgraph Presentation["Portal UI (Vite + React + TypeScript + Tailwind + React Flow)"]
        Portal["ConnectedOps Console — GCP Console Light Theme"]
    end

    CSV --> ELT
    ELT --> GCSOps
    ELT --> BQData
    BQData --> Dataplex
    ELT -- "Execution, DQ & Schema Events" --> Bus
    Dataplex -- "Catalog & Lineage Sync" --> GraphSvc
    Bus --> InvSvc
    Bus --> DQSvc
    Bus --> SLASvc

    GraphSvc <--> BQOps
    InvSvc <--> BQOps
    DQSvc <--> BQOps
    DecSvc <--> BQOps
    DecSvc <--> GCSOps
    SLASvc <--> BQOps
    ChgSvc <--> BQOps

    InvSvc --> ADK
    DecSvc --> ADK
    ChgSvc --> ADK
    ADK <--> Vertex
    ADK --> Guard
    Guard --> API

    DecSvc --> ActionPort
    DecSvc --> RunbookPort
    RunbookPort <--> GCSOps
    RunbookPort <--> BQOps

    Portal <--> API
    API --> Deterministic
```

### 2.2 Hexagonal Backend Module Boundaries

| Layer | Package | Allowed Dependencies | Forbidden Dependencies |
| :--- | :--- | :--- | :--- |
| **Domain** | `connectedops.domain` | Python stdlib, `pydantic` | `google.cloud.*`, `google.adk`, `fastapi` |
| **Ports** | `connectedops.ports` | `connectedops.domain`, `typing.Protocol` | Concrete GCP SDKs, HTTP frameworks |
| **Deterministic Services** | `connectedops.services` | `domain`, `ports`, `yaml` | `google.adk`, `google.genai`, Vertex AI SDKs |
| **Agents (Reasoning)** | `connectedops.agents` | `domain`, `ports`, `services` (read-only tools), `google.adk` | Direct BigQuery write adapters, `ActionExecutor` |
| **Adapters** | `connectedops.adapters` | `domain`, `ports`, `google-cloud-*`, `httpx` | Business rule orchestration |
| **API / Workers** | `connectedops.api` | All layers via DI container | Unauthenticated mutating routes |

---

## 3. Data & Knowledge Graph Architecture

### 3.1 Olist E-Commerce Medallion & Privacy-Safe Data Product Pipeline

The 9 CSV files in `Dataset/` are staged to GCS (`gs://${GCS_BUCKET}/raw/olist/v1/`) and loaded into `olist_raw` with explicit schemas (`allow_quoted_newlines=True` for `olist_order_reviews_dataset.csv`). Note `olist_products_dataset.csv` source column spellings `product_name_lenght` / `product_description_lenght` are preserved in `olist_raw.products` and normalized in `olist_curated.product_catalog`.

For customer PII protection, `olist_products.customer360` replaces raw `customer_unique_id` / `customer_zip_code_prefix` with a deterministic SHA-256 `customer_key_hash` (`TO_HEX(SHA256(CAST(customer_unique_id AS STRING)))`).

```mermaid
flowchart LR
    subgraph Raw["olist_raw (Bronze)"]
        R1["customers"]
        R2["orders"]
        R3["order_items"]
        R4["order_payments"]
        R5["order_reviews"]
        R6["products"]
        R7["sellers"]
        R8["geolocation"]
        R9["category_translation"]
    end

    subgraph Curated["olist_curated (Silver)"]
        C1["customer_master"]
        C2["order_facts"]
        C3["seller_performance"]
        C4["product_catalog"]
    end

    subgraph Products["olist_products (Gold Data Products)"]
        P1["customer360 (Tier-1, hashed customer_key_hash, customer_segment)"]
        P2["commercial_analytics (Tier-1)"]
        P3["delivery_sla_mart (Tier-2)"]
    end

    subgraph Apps["Governed Catalog Assets"]
        A1["Application: Customer Retention App"]
        A2["Application: Commercial Analytics Dashboard"]
        BS["BusinessService: Commercial Analytics (TIER_1, SLA 06:00 UTC)"]
    end

    R1 --> C1
    R2 --> C2
    R3 --> C2
    R4 --> C2
    R5 --> C2
    R3 --> C3
    R5 --> C3
    R7 --> C3
    R6 --> C4
    R9 --> C4
    C1 --> P1
    C2 --> P1
    C2 --> P2
    C4 --> P2
    C2 --> P3
    C3 --> P3
    P1 --> A1
    P1 --> A2
    P2 --> A2
    P3 --> A2
    A1 --> BS
    A2 --> BS
```

### 3.2 Canonical Knowledge Graph & Operational Tables (`connectedops_ops`)

* **Canonical URN Scheme**: `dataset://bq/{dataset}/{table}`, `pipeline://olist/{pipeline_name}`, `dataproduct://{domain}/{name}`, `app://{name}`, `service://{name}`, `owner://{team_slug}`, `workload://{name}`, `platform://{name}`, `resource://gcs/{bucket}` / `resource://{gcp_type}/{id}`.
* **BigQuery Property Graph**: `connectedops_ops.connectedops_graph` defined over `kg_nodes` and `kg_edges`, combining BigQuery GQL `ANY SHORTEST` quantified path queries for fast reachability with cycle-safe recursive path queries (`NOT next_node IN UNNEST(visited_nodes)`) for full simple-path evidence, source-scoped stale-edge deactivation, and `knowledge_quality_issues` (`is_resolved`) defect lifecycle tracking.
* **Operational Store**: Partitioned/clustered BigQuery tables for `pipeline_executions`, `operational_signals`, `dq_results`, `investigations`, `runbooks`, `decisions`, `recovery_actions`, `learned_cases`, `sla_risk_events`, and `change_assessments`.

---

## 4. Security, Privacy & Observability

* **AuthContext Port**: `AUTH_MODE=local_header` locally (`X-ConnectedOps-User`, `X-ConnectedOps-Role`) transitioning to `AUTH_MODE=iap_jwt` on Cloud Run.
* **Secret & PII Redaction**: `SecretRedactor` scrubs credentials, tokens, and PII fields before logs or `gemini-2.5-pro` prompts.
* **End-to-End Telemetry**: `X-Correlation-ID` propagates across Python ELT runner -> Event Bus -> FastAPI -> BigQuery job labels -> ADK calls -> Portal UI.

---

## 5. Architecture Decision Records (ADRs)

* **ADR-001**: Neuro-Symbolic Separation + Deterministic `CitationGuard`.
* **ADR-002**: Hybrid BigQuery Property Graph + Path-Tracked Cycle-Safe Recursive Traversal.
* **ADR-003**: Hexagonal Ports & Adapters for Local-First GCP Parity.
* **ADR-004**: Python ELT Runner over Cloud Composer for V1 (real BigQuery SQL + cost-free idle footprint).
* **ADR-005**: Versioned GCS + BigQuery Runbook Store behind `RunbookRetriever` Port (Vertex AI Search toggle-ready).
