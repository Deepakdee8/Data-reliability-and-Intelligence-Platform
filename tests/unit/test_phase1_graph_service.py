"""Phase 1 DO-03 deterministic GraphService & KnowledgeGraphBuilder unit tests."""

from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path

import pytest
from connectedops.adapters.dataplex_adapter import extract_owner_from_aspects
from connectedops.adapters.lineage_adapter import parse_lineage_fqn
from connectedops.core.exceptions import AdapterDegradedError, ValidationError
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
    DependencyPath,
    KnowledgeQualityIssue,
    PathHop,
    TraversalMetadata,
    TraversalResult,
    TraversedEntity,
)
from connectedops.ports.repositories import EventDispatcher
from connectedops.services.graph_service import GraphService, KnowledgeGraphBuilder


class FakeGraphRepository:
    """In-memory cycle-safe GraphRepository double for fast deterministic testing."""

    def __init__(self) -> None:
        self.nodes: dict[str, CanonicalNode] = {}
        self.edges: dict[str, CanonicalEdge] = {}
        self.issues: dict[str, KnowledgeQualityIssue] = {}

    def get_latest_graph_version(self) -> str:
        return "gv-fake"

    def get_node(self, node_id: str) -> CanonicalNode | None:
        return self.nodes.get(node_id)

    def list_nodes(self, asset_type: str | None = None, limit: int = 200) -> list[CanonicalNode]:
        vals = list(self.nodes.values())
        if asset_type:
            vals = [n for n in vals if n.asset_type.value == asset_type]
        return vals[:limit]

    def upsert_nodes_and_edges(
        self,
        nodes: list[CanonicalNode],
        edges: list[CanonicalEdge],
        correlation_id: str,
        *,
        authoritative_sources: list[str] | None = None,
    ) -> tuple[int, int]:
        for n in nodes:
            self.nodes[n.node_id] = n
        for e in edges:
            self.edges[e.edge_id] = e
        if authoritative_sources:
            active_ids = {e.edge_id for e in edges}
            for eid, edge in list(self.edges.items()):
                if edge.source_system in authoritative_sources and eid not in active_ids:
                    self.edges[eid] = edge.model_copy(update={"is_active": False})
        return len(nodes), len(edges)

    def record_quality_issues(
        self, issues: list[KnowledgeQualityIssue], correlation_id: str
    ) -> int:
        for i in issues:
            self.issues[i.issue_id] = i
        return len(issues)

    def list_quality_issues(
        self, limit: int = 100, include_resolved: bool = False
    ) -> list[KnowledgeQualityIssue]:
        vals = list(self.issues.values())
        if not include_resolved:
            vals = [i for i in vals if not i.is_resolved]
        return vals[:limit]

    def traverse(
        self,
        *,
        root_node_id: str,
        direction: TraversalDirection,
        max_depth: int,
        relationship_filters: list[RelationshipType],
        max_rows: int,
        correlation_id: str,
    ) -> TraversalResult:
        allowed_rels = set(relationship_filters)
        queue: deque[tuple[str, list[str], list[PathHop], int]] = deque(
            [(root_node_id, [root_node_id], [], 0)]
        )
        grouped_paths: dict[str, list[DependencyPath]] = defaultdict(list)

        while queue:
            curr, visited, hops, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for edge in self.edges.values():
                if not edge.is_active or edge.relationship_type not in allowed_rels:
                    continue
                if direction == TraversalDirection.DOWNSTREAM and edge.src_node_id == curr:
                    nxt = edge.dst_node_id
                elif direction == TraversalDirection.UPSTREAM and edge.dst_node_id == curr:
                    nxt = edge.src_node_id
                else:
                    continue
                if nxt in visited:
                    continue
                hop = PathHop(
                    edge_id=edge.edge_id,
                    src_node_id=edge.src_node_id,
                    dst_node_id=edge.dst_node_id,
                    relationship_type=edge.relationship_type,
                    source_system=edge.source_system,
                    source_ref=edge.source_ref,
                )
                new_hops = [*hops, hop]
                grouped_paths[nxt].append(DependencyPath(depth=depth + 1, hops=new_hops))
                queue.append((nxt, [*visited, nxt], new_hops, depth + 1))

        entities = [
            TraversedEntity(
                node=self.nodes[nid],
                min_depth=min(p.depth for p in paths),
                paths=paths,
                owner_available=bool(self.nodes[nid].owner),
                criticality_available=self.nodes[nid].criticality != Criticality.UNKNOWN,
            )
            for nid, paths in grouped_paths.items()
            if nid in self.nodes
        ]
        return TraversalResult(
            metadata=TraversalMetadata(
                root_node_id=root_node_id,
                direction=direction,
                max_depth=max_depth,
                relationship_filters=relationship_filters,
                graph_version="gv-fake",
                total_unique_entities=len(entities),
                total_paths_returned=sum(len(e.paths) for e in entities),
            ),
            root_node=self.nodes.get(root_node_id),
            entities=entities,
        )


class StubDispatcher(EventDispatcher):
    def __init__(self) -> None:
        self.events = []

    def subscribe(self, event_type: str, handler) -> None:
        pass

    async def publish(self, event) -> None:
        self.events.append(event)


def _node(nid: str, name: str, owner: str | None = "owner://team") -> CanonicalNode:
    return CanonicalNode(
        node_id=nid,
        asset_type=AssetType.DATASET,
        display_name=name,
        owner=owner,
        criticality=Criticality.TIER_1 if owner else Criticality.UNKNOWN,
        source_system="test",
        source_ref="test",
        graph_version="gv-1",
    )


def _edge(
    eid: str, src: str, dst: str, rel: RelationshipType = RelationshipType.FEEDS
) -> CanonicalEdge:
    return CanonicalEdge(
        edge_id=eid,
        src_node_id=src,
        dst_node_id=dst,
        relationship_type=rel,
        source_system="test",
        source_ref="test",
        graph_version="gv-1",
    )


def test_cyclic_graph_and_diamond_alternate_paths() -> None:
    """DO-03 AC2/AC4/AC5: Cycles terminate safely; diamond paths preserve all evidence paths."""
    repo = FakeGraphRepository()
    repo.upsert_nodes_and_edges(
        [
            _node("n://root", "Root"),
            _node("n://left", "Left"),
            _node("n://right", "Right"),
            _node("n://sink", "Sink"),
        ],
        [
            _edge("e1", "n://root", "n://left"),
            _edge("e2", "n://root", "n://right"),
            _edge("e3", "n://left", "n://sink"),
            _edge("e4", "n://right", "n://sink"),
            _edge("e5", "n://sink", "n://root"),  # Cycle back to root!
        ],
        "corr-1",
    )
    svc = GraphService(
        settings=Settings(gcp_project_id="p", gcs_bucket="b"),
        repo=repo,
        catalog_source=None,  # type: ignore[arg-type]
        lineage_source=None,  # type: ignore[arg-type]
        event_dispatcher=StubDispatcher(),
    )

    res = svc.traverse(
        root_node_id="n://root",
        direction=TraversalDirection.DOWNSTREAM,
        max_depth=5,
    )
    by_id = {e.node.node_id: e for e in res.entities}
    assert set(by_id.keys()) == {"n://left", "n://right", "n://sink"}
    # Deduplicated sink preserves BOTH alternate paths (via left and via right)
    assert len(by_id["n://sink"].paths) == 2

    with pytest.raises(ValidationError):
        svc.traverse(root_node_id="n://root", direction=TraversalDirection.DOWNSTREAM, max_depth=99)


def test_knowledge_quality_defects_detected_without_guessing() -> None:
    """DO-03 AC7: Missing owners, ambiguous names, and dangling edges emit KnowledgeQualityIssue."""
    builder = KnowledgeGraphBuilder(governance_path=Path("nonexistent.yaml"), datasets=[])
    nodes, valid_edges, issues = builder.build(
        catalog_nodes=[
            _node("n://a", "DuplicateName", owner=None),
            _node("n://b", "DuplicateName", owner="owner://ok"),
        ],
        lineage_edges=[_edge("e_dangling", "n://a", "n://missing_dst")],
        graph_version="gv-test",
    )
    assert len(nodes) == 2
    assert len(valid_edges) == 0  # dangling edge excluded
    issue_types = {i.issue_type for i in issues}
    assert KnowledgeQualityIssueType.MISSING_OWNER in issue_types
    assert KnowledgeQualityIssueType.MISSING_CRITICALITY in issue_types
    assert KnowledgeQualityIssueType.AMBIGUOUS_NAME in issue_types
    assert KnowledgeQualityIssueType.DANGLING_EDGE in issue_types


@pytest.mark.asyncio
async def test_sync_degrades_gracefully_on_dataplex_and_lineage_outage() -> None:
    """INV-04: Adapter failures mark degraded_sources while syncing governed YAML cleanly."""

    class FailingCatalog:
        def fetch_dataset_nodes(self, datasets, graph_version, correlation_id):
            raise AdapterDegradedError("dataplex", "simulated timeout")

    class FailingLineage:
        def fetch_table_lineage_edges(
            self, datasets, graph_version, correlation_id, *, target_fqns=None
        ):
            raise AdapterDegradedError("data_lineage", "simulated 503")

    repo = FakeGraphRepository()
    dispatcher = StubDispatcher()
    svc = GraphService(
        settings=Settings(gcp_project_id="p", gcs_bucket="b"),
        repo=repo,
        catalog_source=FailingCatalog(),
        lineage_source=FailingLineage(),
        event_dispatcher=dispatcher,
    )

    report = await svc.sync_graph("corr-degraded")
    assert set(report.degraded_sources) == {"dataplex", "data_lineage"}
    assert report.nodes_upserted > 0
    assert len(dispatcher.events) == 1


@pytest.mark.asyncio
async def test_degraded_lineage_preserves_prior_active_lineage_edges() -> None:
    """Stale-edge deactivation must NOT wipe gcp_data_lineage edges when lineage degrades."""

    class FailingLineage:
        def fetch_table_lineage_edges(
            self, datasets, graph_version, correlation_id, *, target_fqns=None
        ):
            raise AdapterDegradedError("data_lineage", "503 unavailable")

    class EmptyCatalog:
        def fetch_dataset_nodes(self, datasets, graph_version, correlation_id):
            return []

    repo = FakeGraphRepository()
    prior_edge = CanonicalEdge(
        edge_id="prior-lineage-edge",
        src_node_id="n://a",
        dst_node_id="n://b",
        relationship_type=RelationshipType.FEEDS,
        source_system="gcp_data_lineage",
        source_ref="link-1",
        graph_version="gv-old",
        is_active=True,
    )
    repo.edges[prior_edge.edge_id] = prior_edge

    svc = GraphService(
        settings=Settings(gcp_project_id="p", gcs_bucket="b"),
        repo=repo,
        catalog_source=EmptyCatalog(),
        lineage_source=FailingLineage(),
        event_dispatcher=StubDispatcher(),
    )
    report = await svc.sync_graph("corr-preserve")
    assert "data_lineage" in report.degraded_sources
    assert repo.edges["prior-lineage-edge"].is_active is True


def test_gcs_lineage_parsing_and_contacts_aspect_extraction() -> None:
    """Phase 1.5: parse gcs:/bigquery: FQNs, extract contacts aspect, and build GCS nodes."""
    allowed = {"olist_raw", "olist_curated"}
    assert (
        parse_lineage_fqn("bigquery:proj.olist_raw.customers", allowed)
        == "dataset://bq/olist_raw/customers"
    )
    assert parse_lineage_fqn("gcs:my-lakehouse", allowed) == "resource://gcs/my-lakehouse"
    assert parse_lineage_fqn("bigquery:proj.other_ds.tbl", allowed) is None

    class FakeAspect:
        data = {"identities": [{"role": "owner", "id": "data-steward@olist.dev"}]}

    assert (
        extract_owner_from_aspects({"dataplex-types.global.contacts": FakeAspect()})
        == "data-steward@olist.dev"
    )

    builder = KnowledgeGraphBuilder(
        governance_path=Path("nonexistent.yaml"), datasets=["olist_raw"]
    )
    gcs_edge = _edge("e-gcs", "resource://gcs/my-lakehouse", "dataset://bq/olist_raw/customers")
    bq_node = _node("dataset://bq/olist_raw/customers", "customers")
    nodes, edges, _ = builder.build(
        catalog_nodes=[bq_node],
        lineage_edges=[gcs_edge],
        graph_version="gv-gcs",
    )
    node_ids = {n.node_id for n in nodes}
    assert "resource://gcs/my-lakehouse" in node_ids
    assert len(edges) == 1

