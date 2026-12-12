"""Phase 1 live GCP integration tests for DO-03 BigQuery Graph, Dataplex & Data Lineage."""

from __future__ import annotations

import pytest
from connectedops.api.container import get_container
from connectedops.api.main import create_app
from connectedops.domain.enums import TraversalDirection
from fastapi.testclient import TestClient


@pytest.mark.integration
def test_live_graph_sync_idempotency_traversal_and_property_graph() -> None:
    """Verify idempotent sync, upstream/downstream customer360 traversal, and GRAPH_TABLE."""
    app = create_app()
    client = TestClient(app)
    headers = {
        "X-ConnectedOps-User": "integration-tester@connectedops.dev",
        "X-ConnectedOps-Role": "DataOpsEngineer",
    }

    sync1 = client.post("/api/v1/graph/sync", headers=headers)
    assert sync1.status_code == 200, sync1.text
    report1 = sync1.json()
    assert report1["nodes_upserted"] >= 15
    assert report1["edges_upserted"] >= 20

    # Idempotent repeat sync (DO-03 AC6)
    sync2 = client.post("/api/v1/graph/sync", headers=headers)
    assert sync2.status_code == 200
    report2 = sync2.json()
    assert report2["nodes_upserted"] == report1["nodes_upserted"]
    assert report2["edges_upserted"] == report1["edges_upserted"]

    # Downstream blast radius from customer360 reaches Tier-1 Commercial Analytics
    down = client.get(
        "/api/v1/graph/traverse",
        params={
            "node_id": "dataset://bq/olist_products/customer360",
            "direction": "DOWNSTREAM",
            "max_depth": 4,
        },
        headers=headers,
    )
    assert down.status_code == 200, down.text
    down_ids = {e["node"]["node_id"] for e in down.json()["entities"]}
    assert "dataproduct://olist/customer360" in down_ids
    assert "service://commercial_analytics" in down_ids

    # Upstream root-cause chain reaches olist_raw AND GCS bucket CloudResource
    up = client.get(
        "/api/v1/graph/traverse",
        params={
            "node_id": "dataset://bq/olist_products/customer360",
            "direction": "UPSTREAM",
            "max_depth": 5,
        },
        headers=headers,
    )
    assert up.status_code == 200, up.text
    up_ids = {e["node"]["node_id"] for e in up.json()["entities"]}
    assert "dataset://bq/olist_curated/customer_master" in up_ids
    assert "dataset://bq/olist_raw/customers" in up_ids
    assert any(nid.startswith("resource://gcs/") for nid in up_ids)

    # Native BigQuery Property Graph verification (1-hop & GQL ANY SHORTEST)
    container = get_container()
    pg_rows = container.graph_repo.verify_property_graph_neighbors(
        "dataset://bq/olist_products/customer360"
    )
    assert len(pg_rows) >= 1

    shortest_rows = container.graph_repo.traverse_shortest_paths_gql(
        root_node_id="dataset://bq/olist_products/customer360",
        direction=TraversalDirection.DOWNSTREAM,
        max_depth=4,
    )
    assert any(
        r["target_node_id"] == "service://commercial_analytics" for r in shortest_rows
    )
