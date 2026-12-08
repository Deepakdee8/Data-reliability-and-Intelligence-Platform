export type Role =
  | "DataOpsEngineer"
  | "OperationsLead"
  | "ChangeApprover"
  | "Viewer";

export type AssetType =
  | "BusinessService"
  | "Application"
  | "DataProduct"
  | "Dataset"
  | "Pipeline"
  | "Workload"
  | "Platform"
  | "CloudResource";

export type RelationshipType =
  | "supports"
  | "uses"
  | "contains"
  | "feeds"
  | "executes_as"
  | "runs_on"
  | "composed_of"
  | "owned_by";

export type Criticality = "TIER_1" | "TIER_2" | "TIER_3" | "UNKNOWN";

export type TraversalDirection = "UPSTREAM" | "DOWNSTREAM";

export interface CanonicalNode {
  node_id: string;
  asset_type: AssetType;
  display_name: string;
  owner: string | null;
  criticality: Criticality;
  classification: string | null;
  sla_target_json: Record<string, unknown>;
  metadata_json: Record<string, unknown>;
  source_system: string;
  source_ref: string;
  graph_version: string;
  updated_at: string;
}

export interface PathHop {
  edge_id: string;
  src_node_id: string;
  dst_node_id: string;
  relationship_type: RelationshipType;
  source_system: string;
  source_ref: string;
}

export interface DependencyPath {
  depth: number;
  hops: PathHop[];
}

export interface TraversedEntity {
  node: CanonicalNode;
  min_depth: number;
  paths: DependencyPath[];
  owner_available: boolean;
  criticality_available: boolean;
}

export interface TraversalMetadata {
  root_node_id: string;
  direction: TraversalDirection;
  max_depth: number;
  relationship_filters: RelationshipType[];
  graph_version: string;
  query_timestamp: string;
  degraded: boolean;
  degraded_reasons: string[];
  total_unique_entities: number;
  total_paths_returned: number;
  bytes_billed: number;
}

export interface TraversalResult {
  metadata: TraversalMetadata;
  root_node: CanonicalNode | null;
  entities: TraversedEntity[];
}

export interface KnowledgeQualityIssue {
  issue_id: string;
  issue_type: string;
  entity_ref: string;
  severity: string;
  description: string;
  source_system: string;
  graph_version: string;
  detected_at: string;
}

export interface GraphSyncReport {
  graph_version: string;
  correlation_id: string;
  nodes_upserted: number;
  edges_upserted: number;
  quality_issues_recorded: number;
  degraded_sources: string[];
  synced_at: string;
}

export interface HealthStatus {
  status: string;
  gcp_project_id: string;
  gcp_region: string;
  auth_mode: string;
  caller_user: string;
  caller_role: Role;
  event_bus_mode: string;
  correlation_id: string;
}
