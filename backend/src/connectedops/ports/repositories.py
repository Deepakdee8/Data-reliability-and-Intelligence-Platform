"""Port (Protocol) interfaces enforcing Hexagonal architecture boundaries."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Protocol

from connectedops.domain.enums import RelationshipType, TraversalDirection
from connectedops.domain.graph import (
    CanonicalEdge,
    CanonicalNode,
    KnowledgeQualityIssue,
    TraversalResult,
)
from connectedops.domain.signals import DomainEvent


class GraphRepository(Protocol):
    """Persistence and traversal port for the Canonical Knowledge Graph."""

    def get_latest_graph_version(self) -> str: ...

    def get_node(self, node_id: str) -> CanonicalNode | None: ...

    def list_nodes(
        self, asset_type: str | None = None, limit: int = 200
    ) -> list[CanonicalNode]: ...

    def upsert_nodes_and_edges(
        self,
        nodes: list[CanonicalNode],
        edges: list[CanonicalEdge],
        correlation_id: str,
        *,
        authoritative_sources: list[str] | None = None,
    ) -> tuple[int, int]: ...

    def record_quality_issues(
        self, issues: list[KnowledgeQualityIssue], correlation_id: str
    ) -> int: ...

    def list_quality_issues(
        self, limit: int = 100, include_resolved: bool = False
    ) -> list[KnowledgeQualityIssue]: ...

    def traverse(
        self,
        *,
        root_node_id: str,
        direction: TraversalDirection,
        max_depth: int,
        relationship_filters: list[RelationshipType],
        max_rows: int,
        correlation_id: str,
    ) -> TraversalResult: ...


class CatalogSource(Protocol):
    """Metadata discovery source (e.g., Dataplex Universal Catalog)."""

    def fetch_dataset_nodes(
        self, datasets: list[str], graph_version: str, correlation_id: str
    ) -> list[CanonicalNode]: ...


class LineageSource(Protocol):
    """Lineage extraction source (e.g., GCP Data Lineage API)."""

    def fetch_table_lineage_edges(
        self,
        datasets: list[str],
        graph_version: str,
        correlation_id: str,
        *,
        target_fqns: list[str] | None = None,
    ) -> list[CanonicalEdge]: ...


EventHandler = Callable[[DomainEvent], Awaitable[None] | None]


class EventDispatcher(Protocol):
    """Observer/PubSub event distribution port."""

    def subscribe(self, event_type: str, handler: EventHandler) -> None: ...

    async def publish(self, event: DomainEvent) -> None: ...
