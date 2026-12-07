Connected Intelligence Operations



DataOps User Stories: Scope, Understanding and Acceptance Criteria







Purpose Team-ready delivery scope for six DataOps stories that enhance the ConnectedOps platform through evidence, graph context, deterministic intelligence, agent-assisted decisions, governed execution and learning.







Scope



Operating boundary



Autonomy



Six vertical DataOps capabilities



Integrate systems of record; do not replace them



L0–L3 with explicit human approval for execution







KNOWLEDGE



Resolve canonical assets, ownership, SLA and dependencies.



INVESTIGATE



Gather evidence and establish what happened.



DIAGNOSE



Calculate cause, impact and risk.



DECIDE



Rank recommendations and capture human decision.



CLOSE LOOP



Act through adapters, observe recovery and learn.







1\. Scope baseline and working assumptions



The base ConnectedOps framework is assumed to be available, including the portal/API skeleton, Vertex AI-based reasoning orchestration, Dataplex Universal Catalog integration, BigQuery operational storage and graph model, evidence/provenance conventions, authentication, logging and CI/CD. These six stories focus on adding DataOps intelligence, not rebuilding the platform foundation.



1.1 Non-negotiable design principles



Knowledge before automation.



Agents reason and explain; deterministic services calculate graph traversal, correlation, impact, risk and policy outcomes.



Every material claim, recommendation and decision must carry evidence and provenance.



Unknown or missing context must be shown as unavailable, never inferred as fact.



Existing monitoring, catalog, ITSM, CI/CD and execution platforms remain systems of record/execution.



Production-like actions require a recorded decision and explicit human approval; no unbounded autonomous action.



1.2 Target GCP implementation baseline



Capability



Selected technology



Governed catalog and lineage



Dataplex Universal Catalog / Data Lineage



Graph persistence and traversal



BigQuery Knowledge Graph / property graph queries



Operational intelligence store



BigQuery



Evidence objects and documents



Cloud Storage



Reasoning and agent orchestration



Vertex AI, Gemini, Agent Engine / Google ADK



Deterministic services and APIs



Python services on Cloud Run



Events and triggering



Pub/Sub and Eventarc



Controlled process execution



Cloud Workflows and Cloud Run action adapters



Runbook / document retrieval



Vertex AI Search where unstructured retrieval is required



2\. Portfolio summary and recommended sequence



ID



Story



Core question



Operating mode



DO-01



Intelligent Pipeline Failure Investigation



What happened and why?



Reactive



DO-02



Data Quality Impact Intelligence



Can the data be trusted, and what is affected?



Reactive / contextual



DO-03



Data Lineage and Blast Radius Intelligence



What is connected and impacted?



Contextual



DO-04



Evidence-Based Recovery Recommendation and Learning



What should be done, and did it work?



Assisted



DO-05



Proactive Data Freshness and SLA Risk



What is likely to breach next?



Proactive



DO-06



Data Change Impact and Release Risk



Is the proposed change safe?



Preventive



Recommended delivery order: DO-01 → DO-03 → DO-02 → DO-04 → DO-05 → DO-06. If parallelized, DO-03 should be treated as the shared graph capability consumed by the other streams.











DO-01 Intelligent Pipeline Failure Investigation



Core question: What happened and why?







Primary persona



DataOps Engineer



Platform outcome



Evidence-backed investigation and structured probable-cause analysis for pipeline failures.



User story



As a DataOps Engineer, I want ConnectedOps to automatically investigate a failed or delayed data pipeline by correlating execution status, logs, alerts, recent changes, data-quality results and historical incidents, so that I can quickly understand what happened and the probable cause.



Scope and implementation intent



Trigger an investigation from a failed, delayed or manually selected pipeline execution.



Normalize and persist PipelineExecution, Alert, Event, LogEvidence, Change, Incident and DataQualityResult records in BigQuery.



Resolve each signal to canonical pipeline, dataset, data product, owner and applicable SLA context.



Present an ordered timeline that separates observed facts, deterministic correlations and agent-generated hypotheses.



Required inputs and context



Pipeline execution identifier and canonical pipeline ID.



Cloud Logging / Monitoring evidence or equivalent source adapter output.



Recent deployment and change records.



Data-quality results and upstream freshness status.



Historical incidents and resolutions linked to the same or structurally similar assets.



Processing and decision logic



Use configurable time windows and rules to correlate signals.



Rank relevant recent changes, but do not declare temporal proximity as causation.



Use deterministic services for correlation; Gemini may assemble and explain hypotheses only after tool retrieval.



Return root cause not established where evidence is insufficient or conflicting.



Expected outputs



Investigation record with stable correlation ID.



Evidence timeline with source and timestamp.



Structured RCA: symptom, suspected cause, contributing factors, conflicting evidence and confidence quality.



Links to owner, SLA, upstream/downstream context and similar historical cases.



Acceptance criteria



AC1. A failed or delayed pipeline automatically creates or enriches an investigation.



AC2. Every operational signal contains timestamp, source, canonical entity reference, state/severity and evidence reference.



AC3. Relevant logs, alerts, DQ results and recent changes are retrieved within configurable windows.



AC4. Every proposed cause cites evidence; conflicting evidence remains visible.



AC5. Insufficient evidence returns root cause not established.



AC6. Connector failure produces degraded-evidence status instead of terminating or fabricating the investigation.



AC7. The investigation can be resumed and is stored for future retrieval.



Non-functional and control requirements



Same input data produces the same core correlation result.



All tool calls and retrievals are auditable.



No credential or sensitive payload is written to logs.



Investigation latency and adapter failures are observable.



Dependencies



Canonical entity model and Context API.



Operational signal schema and source-adapter contract.



BigQuery operational datasets and evidence conventions.



Out of scope



Replacing Cloud Monitoring, Logging, orchestration or ITSM systems.



Direct automated remediation.



ML-based causal inference in the first release.



Demonstration scenario



Demo: A Customer360 pipeline fails after a schema deployment. ConnectedOps correlates the error, the change and downstream freshness, then returns an evidence-linked probable cause or an explicit not-established outcome.











DO-02 Data Quality Impact Intelligence



Core question: Can the data be trusted, and what is affected?







Primary persona



DataOps Engineer / Data Product Owner



Platform outcome



Enrich data-quality events with downstream consumer and business context.



User story



As a DataOps Engineer, I want ConnectedOps to correlate a data-quality failure with affected datasets, data products, consumers and business services, so that I can prioritize remediation based on business impact rather than technical severity alone.



Scope and implementation intent



Support freshness, completeness, validity, uniqueness, referential-integrity and volume-anomaly results.



Resolve the failed DQ rule to its canonical dataset/field and Data Product.



Traverse to downstream datasets, pipelines, dashboards/applications and supported Business Services.



Calculate technical and business impact independently from narrative generation.



Required inputs and context



DQ rule ID, dimension, threshold, observed value, timestamp and target asset.



Catalog ownership, classification, criticality and SLA/SLO metadata.



BigQuery graph nodes and edges representing downstream consumers.



Processing and decision logic



Evaluate pass/fail and severity deterministically.



Traverse only configured relationship types and maximum depth.



Deduplicate affected entities and preserve the dependency path for each.



Distinguish confirmed impact from possible impact when context is incomplete.



Expected outputs



DQ incident summary with observed value versus threshold.



Affected Data Products, datasets, pipelines, dashboards/applications and Business Services.



Owner, criticality and SLA context where available.



Prioritized impact summary and evidence paths.



Acceptance criteria



AC1. Every DQ event maps to a canonical dataset or is flagged as unresolved.



AC2. Observed value, threshold, rule version and source are visible.



AC3. Downstream consumers are identified through graph traversal, not Gemini-generated relationships.



AC4. Every impacted entity includes a dependency path.



AC5. Unknown ownership, criticality or business context is explicitly marked unavailable.



AC6. Impact ranking is reproducible from visible inputs.



AC7. Investigation can be initiated from a high-severity DQ result.



Non-functional and control requirements



DQ ingestion is idempotent.



Rule and threshold versions are retained.



Large fan-out queries use bounded traversal and recorded query limits.



Dependencies



DO-03 graph and lineage capability.



Dataplex metadata and ownership.



BigQuery DQ result schema and source adapter.



Out of scope



Building a full DQ rules engine.



Changing source-system DQ thresholds automatically.



Guessing consumer/business impact where relationships are absent.



Demonstration scenario



Demo: Email completeness for Customer Master falls from 99.4% to 72.8%. ConnectedOps identifies Customer360, downstream analytics datasets, dashboards and the high-criticality Commercial Analytics service.











DO-03 Data Lineage and Blast Radius Intelligence



Core question: What is connected and impacted?







Primary persona



DataOps Engineer / Reliability Engineer



Platform outcome



Reusable deterministic graph service for upstream cause paths and downstream impact paths.



User story



As a DataOps Engineer, I want ConnectedOps to traverse upstream and downstream data dependencies when a dataset or pipeline is affected, so that I can immediately understand both the potential root-cause path and the blast radius.



Scope and implementation intent



Materialize canonical nodes and edges in BigQuery from Dataplex lineage, configuration and approved source adapters.



Support asset types including BusinessService, Application, DataProduct, Dataset, Pipeline, Workload, Platform and CloudResource.



Support relationships such as supports, uses, contains, feeds, executes\_as, runs\_on, composed\_of and owned\_by.



Expose traversal through a Context/Graph API and user-facing dependency view.



Required inputs and context



Canonical node and edge tables with provenance.



Dataplex lineage and catalog metadata.



Relationship type, direction, effective dates and source-system references.



Processing and decision logic



Perform bounded upstream and downstream graph queries in BigQuery.



Apply relationship filters, maximum depth, cycle safety and deduplication.



Return path-level evidence, not only a flat list of impacted objects.



Produce deterministic structural results for identical graph versions and query inputs.



Expected outputs



Upstream dependency paths for RCA.



Downstream blast radius with canonical asset details.



Business-service, owner and SLA context attached to traversed assets.



Traversal metadata: graph version, query parameters, depth, filters and timestamp.



Acceptance criteria



AC1. Upstream and downstream traversal are both supported.



AC2. Circular relationships do not create infinite traversal.



AC3. Maximum depth and relationship types are configurable.



AC4. Duplicate affected entities are removed without losing alternate relevant paths.



AC5. Each returned entity includes at least one complete evidence-backed dependency path.



AC6. Repeated seed/upsert operations do not create duplicate nodes or edges.



AC7. Missing or invalid relationships fail validation and remain visible as knowledge-quality issues.



Non-functional and control requirements



Graph queries are parameterized, observable and access-controlled.



Traversal performance objectives and query-cost guardrails are defined before scale testing.



Graph version and provenance permit investigation reconstruction.



Dependencies



Canonical entity/relationship standards.



Dataplex lineage integration.



BigQuery property-graph capability and Context API.



Out of scope



LLM-generated graph edges.



Unlimited graph traversal.



Replacing Dataplex governance/search capabilities.



Demonstration scenario



Demo: From a failed Customer360 pipeline, the operator can view an upstream chain to CRM Raw and a downstream chain through datasets, Data Product, dashboards and Commercial Analytics, with every path evidenced.











DO-04 Evidence-Based Recovery Recommendation and Learning



Core question: What should be done, and did it work?







Primary persona



DataOps Engineer / Operations Lead



Platform outcome



Ranked, evidence-backed remediation with approval, controlled execution, observation and learning.



User story



As a DataOps Engineer, I want ConnectedOps to recommend the safest recovery action based on root cause, blast radius, runbooks, policy and previous resolutions, so that I can recover data services faster while maintaining human control and capturing outcomes for future incidents.



Scope and implementation intent



Retrieve active/versioned runbooks and structurally similar historical incidents.



Combine RCA, impact, SLA risk, prior outcomes and deterministic policy checks.



Return ranked actions with rationale, evidence, expected outcome, risk and approval requirement.



Execute only through Cloud Workflows / controlled action adapters after explicit approval.



Observe pipeline, freshness, DQ and downstream status after action, then write the result to operational knowledge.



Required inputs and context



Completed DO-01 investigation and DO-03 impact paths.



Applicable SLA risk and criticality.



Approved runbooks, known errors, policy and action allow-list.



Prior successful and unsuccessful resolutions.



Processing and decision logic



Exclude inactive/deprecated runbooks.



Use deterministic policy checks before presenting an executable option.



Allow proceed, escalate or take-no-action as valid outcomes.



Gemini explains and ranks supported options; unsupported actions are not proposed.



Expected outputs



Ranked recovery options and risk.



Recommended approver and explicit policy result.



Immutable/versioned Decision Record.



Action request/result, rollback metadata and observed recovery evidence.



Learned case linked to affected entities.



Acceptance criteria



AC1. Every recommendation includes supporting evidence and source/version.



AC2. No recommendation directly executes.



AC3. Policy-blocked actions cannot progress and show the blocked reason.



AC4. No L3 action executes without an approved Decision Record.



AC5. A successful API response alone is not treated as recovery; observed evidence is required.



AC6. Failed or partial recovery is reported honestly and retained.



AC7. A subsequent similar incident can retrieve the completed case, including unsuccessful actions.



Non-functional and control requirements



Stable correlation ID spans investigation, decision, workflow, action and observation.



Sensitive values are excluded from logs and prompts.



Action adapters reject unknown targets and unauthorized requests.



Failure paths remain auditable.



Dependencies



Stories DO-01 through DO-03.



Runbook/document retrieval and operational-history store.



Decision/Approval UI and action-adapter contract.



Out of scope



L4/L5 autonomous remediation.



Direct agent-to-platform execution.



Executing unapproved or unversioned runbooks.



Demonstration scenario



Demo: ConnectedOps recommends restarting a failed pipeline stage or rolling back a schema change. The operator reviews evidence, approves the permitted action, and the system verifies actual data freshness before closing the case.











DO-05 Proactive Data Freshness and SLA Risk



Core question: What is likely to breach next?







Primary persona



DataOps Engineer / Reliability Engineer



Platform outcome



Explainable proactive risk calculation using runtime history, dependency chains, deadlines and criticality.



User story



As a DataOps Engineer, I want ConnectedOps to identify datasets, pipelines and data products at risk of missing freshness or SLA commitments, so that I can intervene before business users experience stale or unavailable data.



Scope and implementation intent



Calculate current execution delay and expected completion from historical BigQuery run data.



Traverse remaining downstream pipeline/dataset/dashboard dependencies.



Resolve freshness requirements, service SLA/SLO, criticality and owner.



Open or enrich a proactive investigation when configurable thresholds are exceeded.



Required inputs and context



Expected start and completion, current status and progress.



Historical duration distributions such as median and P95 by pipeline/version.



Remaining dependency chain and typical durations.



Data freshness target, business-service deadline and criticality.



Processing and decision logic



First release uses deterministic calculation, not an opaque ML prediction.



Expose all inputs and formulas used for Low/Medium/High risk.



Account for expected downstream runtime and defined recovery buffer.



If SLA or history is missing, return risk unavailable or degraded-confidence status.



Expected outputs



Current and estimated completion times.



Freshness/SLA risk with explanation and contributing factors.



Impacted downstream assets and owner.



Recommended preventive actions or escalation, each evidence-backed.



Acceptance criteria



AC1. Historical duration baseline is calculated from a defined and visible time window.



AC2. Current runtime is compared against reproducible baseline values.



AC3. Downstream execution time and applicable deadline are included.



AC4. Calculation inputs and thresholds are visible.



AC5. Missing SLA prevents unsupported breach claims.



AC6. High risk can initiate a proactive investigation and notification.



AC7. Risk recalculates when execution state or dependent-path state changes.



Non-functional and control requirements



Risk calculation is idempotent for the same input snapshot.



Query cost and calculation cadence are configurable.



Alerts are deduplicated and carry a stable risk-event ID.



Dependencies



DO-03 dependency graph.



BigQuery execution history.



Catalog SLA, owner and criticality context.



Out of scope



Advanced ML forecasting in the first release.



Inventing SLA targets.



Automatically rescheduling or scaling pipelines without approval.



Demonstration scenario



Demo: A pipeline is running above its historical P95 duration, two downstream pipelines remain pending, and a 06:00 dashboard freshness deadline is at risk. ConnectedOps explains the estimated 06:17 completion and opens a proactive investigation.











DO-06 Data Change Impact and Release Risk



Core question: Is the proposed change safe?







Primary persona



DataOps Engineer / Data Product Owner / Change Approver



Platform outcome



Preventive change intelligence for selected BigQuery schema and pipeline changes.



User story



As a DataOps Engineer, I want ConnectedOps to assess the downstream impact and operational risk of a proposed data change before deployment, so that I can identify affected consumers, SLA exposure and required controls before the change reaches production.



Scope and implementation intent



First release covers BigQuery schema changes and pipeline code/schedule/configuration changes.



Resolve the changed asset to canonical context and traverse downstream consumers.



Detect supported breaking-change patterns deterministically.



Combine compatibility, dependency, criticality, SLA, policy and historical-change evidence into a risk decision.



Capture post-change validation and compare predicted with actual impact.



Required inputs and context



Change ID, source, environment, target canonical ID, current and proposed definitions, deployment window and approver context.



Dataplex ownership, classification and lineage.



BigQuery graph dependencies and affected paths.



Relevant policy, historical incidents and similar prior changes.



Processing and decision logic



Classify supported changes such as nullable column additions, required additions, rename/removal, datatype changes, dataset deletion and schedule changes.



Raise risk when a breaking change has known downstream consumers or critical/SLA-bound services.



Return Proceed, Proceed with Controls, Hold or Block.



Allow Gemini to explain risk only after deterministic compatibility and impact analysis.



Expected outputs



Affected consumers and complete dependency paths.



Breaking-change findings and visible contributing factors.



Business impact, owner, criticality and SLA exposure.



Release decision recommendation, required tests/approvals and post-change verification plan.



Predicted-versus-actual outcome record.



Acceptance criteria



AC1. A submitted change resolves to a canonical target or is flagged unresolved.



AC2. Downstream dependencies are calculated through BigQuery graph traversal.



AC3. Supported breaking-change conditions are detected deterministically.



AC4. Every risk rating exposes its contributing inputs and evidence.



AC5. High-risk/destructive changes cannot proceed without required approval and controls.



AC6. Unknown policy defaults to safe hold/deny for execution.



AC7. After deployment, pipeline status, DQ and freshness are rechecked.



AC8. Predicted risk and actual outcome are retained for future improvement.



Non-functional and control requirements



Change assessment is versioned and reconstructable.



Risk logic is configuration-driven and testable.



CI/CD integration uses an API contract and cannot bypass enterprise deployment controls.



Dependencies



DO-03 graph service.



Catalog metadata, lineage and policy context.



CI/CD/change-event adapter and post-deployment observation.



Out of scope



All enterprise change types.



Replacing CI/CD or enterprise change management.



Automatic production deployment approval.



Demonstration scenario



Demo: A proposed customer\_segment datatype change affects three known consumers and a Tier-1 Data Product. ConnectedOps returns Hold, identifies required regression tests and owner approval, then validates downstream health after deployment.











9\. Shared delivery requirements across all stories



9.1 Evidence and provenance



Every fact contains source, timestamp, canonical entity and evidence reference.



Facts, deterministic calculations, agent inferences and recommendations are visually and structurally distinct.



Evidence used at decision time is immutable or versioned.



9.2 Error and degraded-mode behavior



Missing catalog context, telemetry, SLA, runbook or policy is shown explicitly.



Partial results are labelled and do not imply success or certainty.



Source outages and tool failures remain auditable.



9.3 Testing expectations



Unit tests for deterministic correlation, traversal, risk and policy logic.



Golden-path and negative-path integration tests using resettable fixtures.



Regression assertions at context, evidence, RCA, impact, recommendation, decision, action and learning stages.



Test data must include cycles, missing ownership, ambiguous names, no runbook, failed action and partial recovery.



9.4 Observability



End-to-end correlation ID.



Investigation latency, BigQuery query failures/cost indicators, adapter/tool failures, model usage, recommendation, decision and action status.



Dashboards and alerts for platform failure, not only business scenarios.



9.5 Security and governance



Least-privilege IAM and service identities.



Secret Manager for credentials; no secrets in code, datasets, logs or prompts.



Dataset-level and column-level controls where operational evidence contains sensitive fields.



Complete decision and action audit trail.



9.6 Definition of Done



Acceptance criteria passed with stored test evidence.



Story demonstrated end to end from a clean/reset state.



Runbook, API contract, schema and operational support notes updated.



Known limitations and deferred backlog documented.



No new capability silently bypasses the L0–L3 or evidence/provenance controls.



10\. Ownership and team assignment guidance



Story



Primary delivery owner



Key collaborators



DO-01



Telemetry/adapter engineer + deterministic correlation developer



DataOps SME, graph/API engineer



DO-02



DQ integration engineer



Graph engineer, Data Product Owner



DO-03



BigQuery graph engineer



Dataplex/metadata engineer, API/UI engineer



DO-04



Vertex AI/ADK engineer + workflow engineer



Policy/security, DataOps SME



DO-05



BigQuery analytics engineer



Reliability SME, graph engineer



DO-06



Change/CI-CD integration engineer



Graph engineer, governance/change approver



11\. Suggested backlog fields



Story owner and technical lead.



Target iteration/release and dependencies.



Source systems and adapters in scope.



Canonical entities and relationship types used.



Datasets/tables/APIs created or changed.



Security/IAM and data-classification impact.



Acceptance-test evidence location.



Demo/reset instructions and expected outputs.



Known limitations, risks and rollback plan.



Architecture decision record or decision-log reference.



12\. Key risks and mitigations



Risk



Mitigation



Poor catalog/graph quality



Treat unresolved IDs and missing relationships as measurable knowledge-quality defects; do not let agents fill the gaps.



BigQuery graph query cost or latency



Use bounded depth, relationship filters, partitioning/materialization where appropriate, query budgets and observability.



False causal claims



Separate temporal correlation from causal conclusion and support root cause not established.



Uncontrolled action



Require Decision Record, deterministic policy check, explicit approver and action adapter.



Alert fatigue



Deduplicate events, apply severity/criticality thresholds and group related evidence into an investigation.



Scope expansion



Lock each story to named source systems, asset types, relationship types and demonstration scenarios.



13\. Source baseline



Connected\_Intelligence\_Operations\_Executive\_Summary.pdf



Connected\_Intelligence\_Operations\_Architecture 1.pdf



Connected\_Intelligence\_Operations\_Capability\_Map 1.pdf



Connected\_Intelligence\_Operations\_Knowledge\_Catalog\_Conceptual\_Model 1.pdf



Connected\_Intelligence\_Operations\_Planning\_Baselines\_5\_6\_7.pdf



Connected\_Intelligence\_Operations\_Iterations\_1\_to\_5\_Delivery\_Plan.pdf



This document translates the baseline into team-ready DataOps stories and includes additional delivery controls, dependencies, ownership guidance, testing, observability, security, risk and Definition of Done items.

