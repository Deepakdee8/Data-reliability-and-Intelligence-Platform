-- ConnectedOps Operational Intelligence & Property Graph Schema (BigQuery)
-- Target Region: Single-region (default us-central1) co-located with Vertex AI & Dataplex

CREATE SCHEMA IF NOT EXISTS `{project}.{raw_dataset}`
OPTIONS(location = "{location}");

CREATE SCHEMA IF NOT EXISTS `{project}.{curated_dataset}`
OPTIONS(location = "{location}");

CREATE SCHEMA IF NOT EXISTS `{project}.{products_dataset}`
OPTIONS(location = "{location}");

CREATE SCHEMA IF NOT EXISTS `{project}.{ops_dataset}`
OPTIONS(location = "{location}");

-- ============================================================================
-- DO-03: Canonical Knowledge Graph Tables & Property Graph
-- ============================================================================
CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.kg_nodes` (
  node_id STRING NOT NULL,
  asset_type STRING NOT NULL,
  display_name STRING NOT NULL,
  owner STRING,
  criticality STRING NOT NULL,
  classification STRING,
  sla_target_json JSON,
  metadata_json JSON,
  source_system STRING NOT NULL,
  source_ref STRING NOT NULL,
  graph_version STRING NOT NULL,
  updated_at TIMESTAMP NOT NULL
)
CLUSTER BY asset_type, node_id;

CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.kg_edges` (
  edge_id STRING NOT NULL,
  src_node_id STRING NOT NULL,
  dst_node_id STRING NOT NULL,
  relationship_type STRING NOT NULL,
  effective_from TIMESTAMP NOT NULL,
  effective_to TIMESTAMP,
  metadata_json JSON,
  source_system STRING NOT NULL,
  source_ref STRING NOT NULL,
  graph_version STRING NOT NULL,
  is_active BOOL NOT NULL,
  updated_at TIMESTAMP NOT NULL
)
CLUSTER BY src_node_id, dst_node_id, relationship_type;

ALTER TABLE `{project}.{ops_dataset}.kg_edges`
ADD COLUMN IF NOT EXISTS metadata_json JSON;

CREATE OR REPLACE PROPERTY GRAPH `{project}.{ops_dataset}.connectedops_graph`
  NODE TABLES (
    `{project}.{ops_dataset}.kg_nodes`
      KEY (node_id)
      LABEL Asset PROPERTIES ALL COLUMNS
  )
  EDGE TABLES (
    `{project}.{ops_dataset}.kg_edges`
      KEY (edge_id)
      SOURCE KEY (src_node_id) REFERENCES `{project}.{ops_dataset}.kg_nodes` (node_id)
      DESTINATION KEY (dst_node_id) REFERENCES `{project}.{ops_dataset}.kg_nodes` (node_id)
      LABEL Relationship PROPERTIES ALL COLUMNS
  );

CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.knowledge_quality_issues` (
  issue_id STRING NOT NULL,
  issue_type STRING NOT NULL,
  entity_ref STRING NOT NULL,
  severity STRING NOT NULL,
  description STRING NOT NULL,
  source_system STRING NOT NULL,
  graph_version STRING NOT NULL,
  is_resolved BOOL,
  resolved_at TIMESTAMP,
  detected_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(detected_at)
CLUSTER BY issue_type, entity_ref;

ALTER TABLE `{project}.{ops_dataset}.knowledge_quality_issues`
ADD COLUMN IF NOT EXISTS is_resolved BOOL,
ADD COLUMN IF NOT EXISTS resolved_at TIMESTAMP;

-- ============================================================================
-- DO-01 / DO-05: Pipeline Execution Telemetry & Normalized Operational Signals
-- ============================================================================
CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.pipeline_executions` (
  execution_id STRING NOT NULL,
  pipeline_id STRING NOT NULL,
  correlation_id STRING NOT NULL,
  stage_name STRING NOT NULL,
  bq_job_ids ARRAY<STRING>,
  status STRING NOT NULL,
  started_at TIMESTAMP NOT NULL,
  ended_at TIMESTAMP,
  duration_sec FLOAT64,
  rows_processed INT64,
  bytes_billed INT64,
  pipeline_version STRING NOT NULL,
  error_message STRING,
  metadata_json JSON
)
PARTITION BY DATE(started_at)
CLUSTER BY pipeline_id, correlation_id, status;

CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.operational_signals` (
  signal_id STRING NOT NULL,
  correlation_id STRING NOT NULL,
  signal_type STRING NOT NULL,
  canonical_entity_id STRING NOT NULL,
  severity STRING NOT NULL,
  state STRING NOT NULL,
  occurred_at TIMESTAMP NOT NULL,
  source_system STRING NOT NULL,
  source_ref STRING NOT NULL,
  evidence_uri STRING NOT NULL,
  summary STRING NOT NULL,
  payload_json JSON,
  ingested_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(occurred_at)
CLUSTER BY canonical_entity_id, correlation_id, signal_type;

-- ============================================================================
-- DO-02: Data Quality Results
-- ============================================================================
CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.dq_results` (
  dq_event_id STRING NOT NULL,
  idempotency_key STRING NOT NULL,
  rule_id STRING NOT NULL,
  rule_version STRING NOT NULL,
  dimension STRING NOT NULL,
  canonical_dataset_id STRING NOT NULL,
  field_name STRING,
  operator STRING NOT NULL,
  threshold FLOAT64 NOT NULL,
  observed_value FLOAT64,
  passed BOOL NOT NULL,
  severity STRING NOT NULL,
  evaluated_at TIMESTAMP NOT NULL,
  source_system STRING NOT NULL,
  evidence_uri STRING NOT NULL,
  details_json JSON
)
PARTITION BY DATE(evaluated_at)
CLUSTER BY canonical_dataset_id, rule_id, passed;

-- ============================================================================
-- DO-01: Investigations
-- ============================================================================
CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.investigations` (
  investigation_id STRING NOT NULL,
  correlation_id STRING NOT NULL,
  trigger_type STRING NOT NULL,
  target_entity_id STRING NOT NULL,
  status STRING NOT NULL,
  evidence_status STRING NOT NULL,
  root_cause_status STRING NOT NULL,
  timeline_json JSON NOT NULL,
  correlations_json JSON NOT NULL,
  hypotheses_json JSON,
  missing_sources ARRAY<STRING>,
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(created_at)
CLUSTER BY target_entity_id, correlation_id, status;

-- ============================================================================
-- DO-04: Runbooks, Decisions, Recovery Actions & Learning Store
-- ============================================================================
CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.runbooks` (
  runbook_id STRING NOT NULL,
  version STRING NOT NULL,
  title STRING NOT NULL,
  status STRING NOT NULL,
  applicable_asset_types ARRAY<STRING>,
  applicable_symptoms ARRAY<STRING>,
  action_type STRING NOT NULL,
  gcs_uri STRING NOT NULL,
  content_sha256 STRING NOT NULL,
  content_markdown STRING NOT NULL,
  approved_by STRING NOT NULL,
  updated_at TIMESTAMP NOT NULL
)
CLUSTER BY runbook_id, status;

CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.decisions` (
  decision_id STRING NOT NULL,
  investigation_id STRING NOT NULL,
  correlation_id STRING NOT NULL,
  selected_option_id STRING NOT NULL,
  action_type STRING NOT NULL,
  policy_result STRING NOT NULL,
  policy_reasons_json JSON NOT NULL,
  decision_outcome STRING NOT NULL,
  approver_id STRING NOT NULL,
  approver_role STRING NOT NULL,
  approved_at TIMESTAMP NOT NULL,
  evidence_snapshot_uri STRING NOT NULL,
  evidence_snapshot_sha256 STRING NOT NULL,
  created_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(created_at)
CLUSTER BY investigation_id, correlation_id, decision_outcome;

CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.recovery_actions` (
  action_id STRING NOT NULL,
  decision_id STRING NOT NULL,
  correlation_id STRING NOT NULL,
  adapter_type STRING NOT NULL,
  target_entity_id STRING NOT NULL,
  action_type STRING NOT NULL,
  execution_status STRING NOT NULL,
  verification_status STRING NOT NULL,
  verification_evidence_json JSON,
  rollback_metadata_json JSON,
  executed_at TIMESTAMP NOT NULL,
  verified_at TIMESTAMP
)
PARTITION BY DATE(executed_at)
CLUSTER BY decision_id, verification_status;

CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.learned_cases` (
  case_id STRING NOT NULL,
  investigation_id STRING NOT NULL,
  correlation_id STRING NOT NULL,
  canonical_entity_id STRING NOT NULL,
  symptom_signature STRING NOT NULL,
  root_cause STRING NOT NULL,
  action_taken STRING NOT NULL,
  outcome STRING NOT NULL,
  summary_json JSON NOT NULL,
  created_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(created_at)
CLUSTER BY canonical_entity_id, outcome;

-- ============================================================================
-- DO-05: Proactive Freshness & SLA Risk Events
-- ============================================================================
CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.sla_risk_events` (
  risk_event_id STRING NOT NULL,
  risk_dedup_key STRING NOT NULL,
  correlation_id STRING NOT NULL,
  pipeline_id STRING NOT NULL,
  target_data_product_id STRING NOT NULL,
  risk_level STRING NOT NULL,
  estimated_completion_at TIMESTAMP,
  deadline_at TIMESTAMP,
  slack_minutes FLOAT64,
  formula_inputs_json JSON NOT NULL,
  linked_investigation_id STRING,
  evaluated_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(evaluated_at)
CLUSTER BY pipeline_id, risk_level;

-- ============================================================================
-- DO-06: Change Impact & Release Risk Assessments
-- ============================================================================
CREATE TABLE IF NOT EXISTS `{project}.{ops_dataset}.change_assessments` (
  assessment_id STRING NOT NULL,
  change_id STRING NOT NULL,
  correlation_id STRING NOT NULL,
  target_entity_id STRING NOT NULL,
  change_type STRING NOT NULL,
  compatibility_findings_json JSON NOT NULL,
  blast_radius_json JSON NOT NULL,
  release_decision STRING NOT NULL,
  required_controls_json JSON NOT NULL,
  explanation_json JSON,
  post_deploy_verification_json JSON,
  predicted_vs_actual_json JSON,
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(created_at)
CLUSTER BY target_entity_id, release_decision;
