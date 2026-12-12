"""DO-03: Deterministic Knowledge Graph Builder, Validator, and Traversal Service."""

from __future__ import annotations

import hashlib
import logging
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from connectedops.adapters.lineage_adapter import make_edge_id
from connectedops.core.exceptions import AdapterDegradedError, EntityNotFoundError, ValidationError
from connectedops.core.settings import Settings
from connectedops.domain.enums import (
    AssetType,
    Criticality,
    KnowledgeQualityIssueType,
    RelationshipType,
    TraversalDirection,
)
from connectedops.domain.graph import (
    CanonicalEdge,
    CanonicalNode,
    GraphSyncReport,
    KnowledgeQualityIssue,
    TraversalResult,
)
from connectedops.domain.signals import DomainEvent
from connectedops.ports.repositories import (
    CatalogSource,
    EventDispatcher,
    GraphRepository,
    LineageSource,
)

logger = logging.getLogger(__name__)

MAX_ALLOWED_TRAVERSAL_DEPTH = 8
MAX_ALLOWED_ROWS = 500


def _make_issue_id(issue_type: str, entity_ref: str) -> str:
    return hashlib.sha256(f"{issue_type}|{entity_ref}".encode()).hexdigest()[:24]


class KnowledgeGraphBuilder:
    """Builder assembling validated canonical nodes, edges, and knowledge quality issues."""

    def __init__(self, governance_path: Path, datasets: list[str]):
        self._governance_path = governance_path
        self._datasets = datasets

    def load_governance(self) -> dict[str, Any]:
        if not self._governance_path.exists():
            return {}
        return yaml.safe_load(self._governance_path.read_text(encoding="utf-8")) or {}

    def build(
        self,
        *,
        catalog_nodes: list[CanonicalNode],
        lineage_edges: list[CanonicalEdge],
        graph_version: str,
    ) -> tuple[list[CanonicalNode], list[CanonicalEdge], list[KnowledgeQualityIssue]]:
        """Merge catalog, lineage, and governed YAML into validated graph entities."""
        gov = self.load_governance()
        overrides: dict[str, dict[str, Any]] = gov.get("dataset_overrides", {})
        nodes_by_id: dict[str, CanonicalNode] = {}

        for node in catalog_nodes:
            override = overrides.get(node.node_id)
            if override:
                node = node.model_copy(
                    update={
                        "owner": override.get("owner", node.owner),
                        "criticality": Criticality(
                            override.get("criticality", node.criticality.value)
                        ),
                        "classification": override.get("classification", node.classification),
                    }
                )
            nodes_by_id[node.node_id] = node

        for raw_node in gov.get("nodes", []):
            nid = raw_node["node_id"]
            nodes_by_id[nid] = CanonicalNode(
                node_id=nid,
                asset_type=AssetType(raw_node["asset_type"]),
                display_name=raw_node["display_name"],
                owner=raw_node.get("owner"),
                criticality=Criticality(raw_node.get("criticality", "UNKNOWN")),
                classification=raw_node.get("classification"),
                sla_target_json=raw_node.get("sla_target") or {},
                metadata_json={"governed_domain": gov.get("domain", "olist_ecommerce")},
                source_system="catalog_governance_yaml",
                source_ref=str(self._governance_path.name),
                graph_version=graph_version,
            )

        # Ensure any dataset referenced in overrides/edges exists even if Dataplex missed it
        for ds_urn, ov in overrides.items():
            if ds_urn not in nodes_by_id:
                parts = ds_urn.replace("dataset://bq/", "").split("/", 1)
                display = f"{parts[0]}.{parts[1]}" if len(parts) == 2 else ds_urn
                nodes_by_id[ds_urn] = CanonicalNode(
                    node_id=ds_urn,
                    asset_type=AssetType.DATASET,
                    display_name=display,
                    owner=ov.get("owner"),
                    criticality=Criticality(ov.get("criticality", "UNKNOWN")),
                    classification=ov.get("classification"),
                    source_system="catalog_governance_yaml",
                    source_ref="dataset_overrides",
                    graph_version=graph_version,
                )

        # Materialize GCS CloudResource nodes referenced in Data Lineage links
        for edge in lineage_edges:
            for endpoint in (edge.src_node_id, edge.dst_node_id):
                if endpoint.startswith("resource://gcs/") and endpoint not in nodes_by_id:
                    bucket_name = endpoint.replace("resource://gcs/", "")
                    ov = overrides.get(endpoint, {})
                    nodes_by_id[endpoint] = CanonicalNode(
                        node_id=endpoint,
                        asset_type=AssetType.CLOUD_RESOURCE,
                        display_name=f"GCS Bucket ({bucket_name})",
                        owner=ov.get("owner", "owner://data-platform"),
                        criticality=Criticality(ov.get("criticality", "TIER_1")),
                        classification=ov.get("classification", "INTERNAL"),
                        source_system="gcp_data_lineage",
                        source_ref=endpoint,
                        graph_version=graph_version,
                    )

        edges_by_id: dict[str, CanonicalEdge] = {e.edge_id: e for e in lineage_edges}
        for raw_edge in gov.get("edges", []):
            src = raw_edge["src"]
            dst = raw_edge["dst"]
            rel = raw_edge["rel"]
            edge_id = make_edge_id(src, rel, dst, "catalog_governance_yaml")
            edges_by_id[edge_id] = CanonicalEdge(
                edge_id=edge_id,
                src_node_id=src,
                dst_node_id=dst,
                relationship_type=RelationshipType(rel),
                source_system="catalog_governance_yaml",
                source_ref=str(self._governance_path.name),
                graph_version=graph_version,
                is_active=True,
            )

        valid_edges, issues = self._validate(nodes_by_id, list(edges_by_id.values()), graph_version)
        return list(nodes_by_id.values()), valid_edges, issues

    def _validate(
        self,
        nodes_by_id: dict[str, CanonicalNode],
        edges: list[CanonicalEdge],
        graph_version: str,
    ) -> tuple[list[CanonicalEdge], list[KnowledgeQualityIssue]]:
        """Detect missing owners, unknown criticality, ambiguous names, and dangling edges."""
        issues: list[KnowledgeQualityIssue] = []

        name_counts = Counter(n.display_name.strip().lower() for n in nodes_by_id.values())
        for node in nodes_by_id.values():
            if not node.owner or node.owner.upper() == "UNKNOWN":
                issues.append(
                    KnowledgeQualityIssue(
                        issue_id=_make_issue_id(
                            KnowledgeQualityIssueType.MISSING_OWNER.value, node.node_id
                        ),
                        issue_type=KnowledgeQualityIssueType.MISSING_OWNER,
                        entity_ref=node.node_id,
                        severity="MEDIUM",
                        description=f"Asset '{node.node_id}' is missing canonical owner.",
                        source_system=node.source_system,
                        graph_version=graph_version,
                    )
                )
            if node.criticality == Criticality.UNKNOWN:
                issues.append(
                    KnowledgeQualityIssue(
                        issue_id=_make_issue_id(
                            KnowledgeQualityIssueType.MISSING_CRITICALITY.value, node.node_id
                        ),
                        issue_type=KnowledgeQualityIssueType.MISSING_CRITICALITY,
                        entity_ref=node.node_id,
                        severity="LOW",
                        description=f"Asset '{node.node_id}' has UNKNOWN criticality tier.",
                        source_system=node.source_system,
                        graph_version=graph_version,
                    )
                )
            if name_counts[node.display_name.strip().lower()] > 1:
                issues.append(
                    KnowledgeQualityIssue(
                        issue_id=_make_issue_id(
                            KnowledgeQualityIssueType.AMBIGUOUS_NAME.value, node.node_id
                        ),
                        issue_type=KnowledgeQualityIssueType.AMBIGUOUS_NAME,
                        entity_ref=node.node_id,
                        severity="LOW",
                        description=(
                            f"Display name '{node.display_name}' collides with another asset."
                        ),
                        source_system=node.source_system,
                        graph_version=graph_version,
                    )
                )

        valid_edges: list[CanonicalEdge] = []
        for edge in edges:
            missing_src = edge.src_node_id not in nodes_by_id
            missing_dst = edge.dst_node_id not in nodes_by_id
            if missing_src or missing_dst:
                issues.append(
                    KnowledgeQualityIssue(
                        issue_id=_make_issue_id(
                            KnowledgeQualityIssueType.DANGLING_EDGE.value, edge.edge_id
                        ),
                        issue_type=KnowledgeQualityIssueType.DANGLING_EDGE,
                        entity_ref=f"{edge.src_node_id}->{edge.dst_node_id}",
                        severity="HIGH",
                        description=(
                            f"Edge '{edge.edge_id}' references unknown endpoint(s): "
                            f"src_missing={missing_src}, dst_missing={missing_dst}."
                        ),
                        source_system=edge.source_system,
                        graph_version=graph_version,
                    )
                )
                continue
            valid_edges.append(edge)

        return valid_edges, issues


class GraphService:
    """Deterministic DO-03 service orchestrating sync, validation, and bounded traversal."""

    def __init__(
        self,
        *,
        settings: Settings,
        repo: GraphRepository,
        catalog_source: CatalogSource,
        lineage_source: LineageSource,
        event_dispatcher: EventDispatcher,
    ):
        self._settings = settings
        self._repo = repo
        self._catalog = catalog_source
        self._lineage = lineage_source
        self._events = event_dispatcher
        self._builder = KnowledgeGraphBuilder(
            governance_path=settings.config_dir / "catalog_governance.yaml",
            datasets=settings.medallion_datasets,
        )

    async def sync_graph(self, correlation_id: str) -> GraphSyncReport:
        """Synchronize Dataplex, Data Lineage, and Governed Catalog into BigQuery KG."""
        graph_version = f"gv-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"
        degraded_sources: list[str] = []

        catalog_nodes: list[CanonicalNode] = []
        try:
            catalog_nodes = self._catalog.fetch_dataset_nodes(
                self._settings.medallion_datasets, graph_version, correlation_id
            )
        except AdapterDegradedError as exc:
            degraded_sources.append(exc.source)

        discovered_fqns = [
            str(n.metadata_json["bq_fqn"])
            for n in catalog_nodes
            if n.metadata_json.get("bq_fqn")
        ]

        lineage_edges: list[CanonicalEdge] = []
        try:
            lineage_edges = self._lineage.fetch_table_lineage_edges(
                self._settings.medallion_datasets,
                graph_version,
                correlation_id,
                target_fqns=discovered_fqns or None,
            )
        except AdapterDegradedError as exc:
            degraded_sources.append(exc.source)

        nodes, valid_edges, issues = self._builder.build(
            catalog_nodes=catalog_nodes,
            lineage_edges=lineage_edges,
            graph_version=graph_version,
        )
        authoritative_sources = ["catalog_governance_yaml"]
        if "data_lineage" not in degraded_sources:
            authoritative_sources.append("gcp_data_lineage")

        nodes_upserted, edges_upserted = self._repo.upsert_nodes_and_edges(
            nodes,
            valid_edges,
            correlation_id,
            authoritative_sources=authoritative_sources,
        )
        issues_recorded = self._repo.record_quality_issues(issues, correlation_id)

        await self._events.publish(
            DomainEvent(
                event_id=f"evt-{uuid.uuid4().hex[:12]}",
                event_type="GraphSynced",
                correlation_id=correlation_id,
                canonical_entity_id="graph://connectedops/canonical",
                source_system="graph_service",
                payload={
                    "graph_version": graph_version,
                    "nodes_upserted": nodes_upserted,
                    "edges_upserted": edges_upserted,
                    "degraded_sources": degraded_sources,
                },
            )
        )

        return GraphSyncReport(
            graph_version=graph_version,
            correlation_id=correlation_id,
            nodes_upserted=nodes_upserted,
            edges_upserted=edges_upserted,
            quality_issues_recorded=issues_recorded,
            degraded_sources=degraded_sources,
        )

    def traverse(
        self,
        *,
        root_node_id: str,
        direction: TraversalDirection,
        max_depth: int = 4,
        relationship_filters: list[RelationshipType] | None = None,
        max_rows: int = 250,
        correlation_id: str = "corr-unbound",
    ) -> TraversalResult:
        """Execute bounded, cycle-safe upstream or downstream traversal."""
        if max_depth < 1 or max_depth > MAX_ALLOWED_TRAVERSAL_DEPTH:
            raise ValidationError(
                f"max_depth must be between 1 and {MAX_ALLOWED_TRAVERSAL_DEPTH}; got {max_depth}."
            )
        if max_rows < 1 or max_rows > MAX_ALLOWED_ROWS:
            raise ValidationError(
                f"max_rows must be between 1 and {MAX_ALLOWED_ROWS}; got {max_rows}."
            )
        root = self._repo.get_node(root_node_id)
        if root is None:
            raise EntityNotFoundError(f"Canonical node '{root_node_id}' was not found.")

        filters = relationship_filters or list(RelationshipType)
        return self._repo.traverse(
            root_node_id=root_node_id,
            direction=direction,
            max_depth=max_depth,
            relationship_filters=filters,
            max_rows=max_rows,
            correlation_id=correlation_id,
        )

    def get_node(self, node_id: str) -> CanonicalNode:
        node = self._repo.get_node(node_id)
        if node is None:
            raise EntityNotFoundError(f"Canonical node '{node_id}' was not found.")
        return node

    def list_nodes(self, asset_type: str | None = None, limit: int = 200) -> list[CanonicalNode]:
        return self._repo.list_nodes(asset_type=asset_type, limit=limit)

    def list_quality_issues(
        self, limit: int = 100, include_resolved: bool = False
    ) -> list[KnowledgeQualityIssue]:
        return self._repo.list_quality_issues(limit=limit, include_resolved=include_resolved)
