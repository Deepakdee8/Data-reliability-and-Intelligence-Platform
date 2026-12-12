"""Canonical Knowledge Graph domain models for DO-03."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from connectedops.domain.enums import (
    AssetType,
    Criticality,
    KnowledgeQualityIssueType,
    RelationshipType,
    TraversalDirection,
)


class CanonicalNode(BaseModel):
    """Immutable canonical graph asset node with provenance."""

    node_id: str
    asset_type: AssetType
    display_name: str
    owner: str | None = None
    criticality: Criticality = Criticality.UNKNOWN
    classification: str | None = None
    sla_target_json: dict[str, Any] = Field(default_factory=dict)
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    source_system: str
    source_ref: str
    graph_version: str
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CanonicalEdge(BaseModel):
    """Immutable directed canonical relationship edge with provenance."""

    edge_id: str
    src_node_id: str
    dst_node_id: str
    relationship_type: RelationshipType
    effective_from: datetime = Field(default_factory=lambda: datetime.now(UTC))
    effective_to: datetime | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    source_system: str
    source_ref: str
    graph_version: str
    is_active: bool = True
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PathHop(BaseModel):
    """Single directed edge hop inside an evidence-backed dependency path."""

    edge_id: str
    src_node_id: str
    dst_node_id: str
    relationship_type: RelationshipType
    source_system: str
    source_ref: str


class DependencyPath(BaseModel):
    """Ordered hop sequence proving connectivity between root and traversed entity."""

    depth: int
    hops: list[PathHop]


class TraversedEntity(BaseModel):
    """Deduplicated impacted or root-cause node with all non-cyclic evidence paths."""

    node: CanonicalNode
    min_depth: int
    paths: list[DependencyPath]
    owner_available: bool
    criticality_available: bool


class TraversalMetadata(BaseModel):
    """Audit metadata accompanying every DO-03 traversal response."""

    root_node_id: str
    direction: TraversalDirection
    max_depth: int
    relationship_filters: list[RelationshipType]
    graph_version: str
    query_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    degraded: bool = False
    degraded_reasons: list[str] = Field(default_factory=list)
    total_unique_entities: int
    total_paths_returned: int
    bytes_billed: int = 0


class TraversalResult(BaseModel):
    """Complete deterministic DO-03 traversal response."""

    metadata: TraversalMetadata
    root_node: CanonicalNode | None = None
    entities: list[TraversedEntity] = Field(default_factory=list)


class KnowledgeQualityIssue(BaseModel):
    """Explicit knowledge defect surfaced instead of guessing missing context."""

    issue_id: str
    issue_type: KnowledgeQualityIssueType
    entity_ref: str
    severity: str
    description: str
    source_system: str
    graph_version: str
    is_resolved: bool = False
    resolved_at: datetime | None = None
    detected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class GraphSyncReport(BaseModel):
    """Summary returned after syncing Dataplex, Lineage, and Governance config."""

    graph_version: str
    correlation_id: str
    nodes_upserted: int
    edges_upserted: int
    quality_issues_recorded: int
    degraded_sources: list[str] = Field(default_factory=list)
    synced_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
