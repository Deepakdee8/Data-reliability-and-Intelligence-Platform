"""DO-03 Context & Knowledge Graph API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from connectedops.api.container import AppContainer, get_container
from connectedops.core.auth import AuthContext, get_auth_context, require_roles
from connectedops.domain.enums import RelationshipType, Role, TraversalDirection
from connectedops.domain.graph import (
    CanonicalNode,
    GraphSyncReport,
    KnowledgeQualityIssue,
    TraversalResult,
)

router = APIRouter(prefix="/api/v1/graph", tags=["DO-03 Knowledge Graph"])
_SYNC_AUTH = require_roles(Role.DATAOPS_ENGINEER, Role.OPERATIONS_LEAD)


@router.post("/sync", response_model=GraphSyncReport)
async def sync_graph(
    request: Request,
    container: AppContainer = Depends(get_container),  # noqa: B008
    _auth: AuthContext = Depends(_SYNC_AUTH),  # noqa: B008
) -> GraphSyncReport:
    """Sync Dataplex catalog, Data Lineage API, and governed YAML into BigQuery KG."""
    corr_id = getattr(request.state, "correlation_id", "corr-sync")
    return await container.graph_service.sync_graph(corr_id)


@router.get("/nodes", response_model=list[CanonicalNode])
def list_nodes(
    asset_type: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    container: AppContainer = Depends(get_container),  # noqa: B008
    _auth: AuthContext = Depends(get_auth_context),  # noqa: B008
) -> list[CanonicalNode]:
    """List canonical graph nodes with optional asset_type filter."""
    return container.graph_service.list_nodes(asset_type=asset_type, limit=limit)


@router.get("/node", response_model=CanonicalNode)
def get_node(
    node_id: str = Query(..., description="Canonical node URN"),
    container: AppContainer = Depends(get_container),  # noqa: B008
    _auth: AuthContext = Depends(get_auth_context),  # noqa: B008
) -> CanonicalNode:
    """Retrieve a single canonical asset node by URN."""
    return container.graph_service.get_node(node_id)


@router.get("/traverse", response_model=TraversalResult)
def traverse_graph(
    request: Request,
    node_id: str = Query(..., description="Starting canonical node URN"),
    direction: TraversalDirection = Query(default=TraversalDirection.DOWNSTREAM),  # noqa: B008
    max_depth: int = Query(default=4, ge=1, le=8),
    rel: list[RelationshipType] | None = Query(default=None),  # noqa: B008
    max_rows: int = Query(default=250, ge=1, le=500),
    container: AppContainer = Depends(get_container),  # noqa: B008
    _auth: AuthContext = Depends(get_auth_context),  # noqa: B008
) -> TraversalResult:
    """Execute bounded, cycle-safe upstream or downstream traversal."""
    corr_id = getattr(request.state, "correlation_id", "corr-traverse")
    return container.graph_service.traverse(
        root_node_id=node_id,
        direction=direction,
        max_depth=max_depth,
        relationship_filters=rel,
        max_rows=max_rows,
        correlation_id=corr_id,
    )


@router.get("/quality-issues", response_model=list[KnowledgeQualityIssue])
def list_quality_issues(
    limit: int = Query(default=100, ge=1, le=500),
    include_resolved: bool = Query(default=False),
    container: AppContainer = Depends(get_container),  # noqa: B008
    _auth: AuthContext = Depends(get_auth_context),  # noqa: B008
) -> list[KnowledgeQualityIssue]:
    """Return recorded knowledge-quality defects (active by default)."""
    return container.graph_service.list_quality_issues(
        limit=limit, include_resolved=include_resolved
    )
