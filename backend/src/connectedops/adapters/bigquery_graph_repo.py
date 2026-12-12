"""BigQuery implementation of GraphRepository using MERGE, CTE paths, and Property Graph."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from google.cloud import bigquery

from connectedops.adapters.bigquery_client import BigQueryExecutor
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


def _row_to_node(row: dict[str, Any]) -> CanonicalNode:
    sla = row.get("sla_target_json")
    meta = row.get("metadata_json")
    return CanonicalNode(
        node_id=row["node_id"],
        asset_type=AssetType(row["asset_type"]),
        display_name=row["display_name"],
        owner=row.get("owner"),
        criticality=Criticality(row.get("criticality") or Criticality.UNKNOWN.value),
        classification=row.get("classification"),
        sla_target_json=json.loads(sla) if isinstance(sla, str) else (sla or {}),
        metadata_json=json.loads(meta) if isinstance(meta, str) else (meta or {}),
        source_system=row["source_system"],
        source_ref=row["source_ref"],
        graph_version=row["graph_version"],
        updated_at=row["updated_at"],
    )


class BigQueryGraphRepository:
    """Repository managing canonical graph persistence and bounded cycle-safe traversals."""

    def __init__(self, settings: Settings, executor: BigQueryExecutor):
        self._settings = settings
        self._bq = executor

    def _tbl(self, name: str) -> str:
        return f"`{self._settings.gcp_project_id}.{self._settings.bq_dataset_ops}.{name}`"

    def get_latest_graph_version(self) -> str:
        sql = f"SELECT MAX(graph_version) AS gv FROM {self._tbl('kg_nodes')}"
        res = self._bq.query(sql, component="graph_repo")
        gv = res.rows[0].get("gv") if res.rows else None
        return str(gv or "uninitialized")

    def get_node(self, node_id: str) -> CanonicalNode | None:
        sql = f"SELECT * FROM {self._tbl('kg_nodes')} WHERE node_id = @node_id LIMIT 1"
        res = self._bq.query(
            sql,
            params=[bigquery.ScalarQueryParameter("node_id", "STRING", node_id)],
            component="graph_repo",
        )
        return _row_to_node(res.rows[0]) if res.rows else None

    def list_nodes(self, asset_type: str | None = None, limit: int = 200) -> list[CanonicalNode]:
        if asset_type:
            sql = (
                f"SELECT * FROM {self._tbl('kg_nodes')} "
                "WHERE asset_type = @asset_type ORDER BY display_name LIMIT @limit"
            )
            params = [
                bigquery.ScalarQueryParameter("asset_type", "STRING", asset_type),
                bigquery.ScalarQueryParameter("limit", "INT64", limit),
            ]
        else:
            sql = (
                f"SELECT * FROM {self._tbl('kg_nodes')} "
                "ORDER BY asset_type, display_name LIMIT @limit"
            )
            params = [bigquery.ScalarQueryParameter("limit", "INT64", limit)]
        res = self._bq.query(sql, params=params, component="graph_repo")
        return [_row_to_node(r) for r in res.rows]

    def upsert_nodes_and_edges(
        self,
        nodes: list[CanonicalNode],
        edges: list[CanonicalEdge],
        correlation_id: str,
        *,
        authoritative_sources: list[str] | None = None,
    ) -> tuple[int, int]:
        """Idempotently MERGE nodes/edges and deactivate edges absent from the snapshot."""
        nodes_count = 0
        edges_count = 0

        if nodes:
            payload = json.dumps(
                [
                    {
                        "node_id": n.node_id,
                        "asset_type": n.asset_type.value,
                        "display_name": n.display_name,
                        "owner": n.owner,
                        "criticality": n.criticality.value,
                        "classification": n.classification,
                        "sla_target_json": json.dumps(n.sla_target_json),
                        "metadata_json": json.dumps(n.metadata_json),
                        "source_system": n.source_system,
                        "source_ref": n.source_ref,
                        "graph_version": n.graph_version,
                        "updated_at": n.updated_at.astimezone(UTC).isoformat(),
                    }
                    for n in nodes
                ]
            )
            merge_nodes_sql = f"""
            MERGE {self._tbl('kg_nodes')} T
            USING (
              SELECT
                JSON_VALUE(item, '$.node_id') AS node_id,
                JSON_VALUE(item, '$.asset_type') AS asset_type,
                JSON_VALUE(item, '$.display_name') AS display_name,
                NULLIF(JSON_VALUE(item, '$.owner'), '') AS owner,
                JSON_VALUE(item, '$.criticality') AS criticality,
                NULLIF(JSON_VALUE(item, '$.classification'), '') AS classification,
                PARSE_JSON(JSON_VALUE(item, '$.sla_target_json')) AS sla_target_json,
                PARSE_JSON(JSON_VALUE(item, '$.metadata_json')) AS metadata_json,
                JSON_VALUE(item, '$.source_system') AS source_system,
                JSON_VALUE(item, '$.source_ref') AS source_ref,
                JSON_VALUE(item, '$.graph_version') AS graph_version,
                TIMESTAMP(JSON_VALUE(item, '$.updated_at')) AS updated_at
              FROM UNNEST(JSON_EXTRACT_ARRAY(@payload)) AS item
            ) S
            ON T.node_id = S.node_id
            WHEN MATCHED THEN UPDATE SET
              asset_type = S.asset_type,
              display_name = S.display_name,
              owner = COALESCE(S.owner, T.owner),
              criticality = IF(S.criticality = 'UNKNOWN', T.criticality, S.criticality),
              classification = COALESCE(S.classification, T.classification),
              sla_target_json = S.sla_target_json,
              metadata_json = S.metadata_json,
              source_system = S.source_system,
              source_ref = S.source_ref,
              graph_version = S.graph_version,
              updated_at = S.updated_at
            WHEN NOT MATCHED THEN INSERT (
              node_id, asset_type, display_name, owner, criticality, classification,
              sla_target_json, metadata_json, source_system, source_ref, graph_version, updated_at
            ) VALUES (
              S.node_id, S.asset_type, S.display_name, S.owner, S.criticality,
              S.classification, S.sla_target_json, S.metadata_json,
              S.source_system, S.source_ref, S.graph_version, S.updated_at
            )
            """
            self._bq.query(
                merge_nodes_sql,
                params=[bigquery.ScalarQueryParameter("payload", "STRING", payload)],
                correlation_id=correlation_id,
                component="graph_sync_nodes",
            )
            nodes_count = len(nodes)

        if edges:
            edge_payload = json.dumps(
                [
                    {
                        "edge_id": e.edge_id,
                        "src_node_id": e.src_node_id,
                        "dst_node_id": e.dst_node_id,
                        "relationship_type": e.relationship_type.value,
                        "effective_from": e.effective_from.astimezone(UTC).isoformat(),
                        "effective_to": e.effective_to.astimezone(UTC).isoformat()
                        if e.effective_to
                        else None,
                        "metadata_json": json.dumps(e.metadata_json),
                        "source_system": e.source_system,
                        "source_ref": e.source_ref,
                        "graph_version": e.graph_version,
                        "is_active": e.is_active,
                        "updated_at": e.updated_at.astimezone(UTC).isoformat(),
                    }
                    for e in edges
                ]
            )
            merge_edges_sql = f"""
            MERGE {self._tbl('kg_edges')} T
            USING (
              SELECT
                JSON_VALUE(item, '$.edge_id') AS edge_id,
                JSON_VALUE(item, '$.src_node_id') AS src_node_id,
                JSON_VALUE(item, '$.dst_node_id') AS dst_node_id,
                JSON_VALUE(item, '$.relationship_type') AS relationship_type,
                TIMESTAMP(JSON_VALUE(item, '$.effective_from')) AS effective_from,
                IF(
                  JSON_VALUE(item, '$.effective_to') IS NULL,
                  NULL,
                  TIMESTAMP(JSON_VALUE(item, '$.effective_to'))
                ) AS effective_to,
                PARSE_JSON(JSON_VALUE(item, '$.metadata_json')) AS metadata_json,
                JSON_VALUE(item, '$.source_system') AS source_system,
                JSON_VALUE(item, '$.source_ref') AS source_ref,
                JSON_VALUE(item, '$.graph_version') AS graph_version,
                CAST(JSON_VALUE(item, '$.is_active') AS BOOL) AS is_active,
                TIMESTAMP(JSON_VALUE(item, '$.updated_at')) AS updated_at
              FROM UNNEST(JSON_EXTRACT_ARRAY(@payload)) AS item
            ) S
            ON T.edge_id = S.edge_id
            WHEN MATCHED THEN UPDATE SET
              is_active = S.is_active,
              effective_to = S.effective_to,
              metadata_json = S.metadata_json,
              graph_version = S.graph_version,
              source_ref = S.source_ref,
              updated_at = S.updated_at
            WHEN NOT MATCHED THEN INSERT (
              edge_id, src_node_id, dst_node_id, relationship_type,
              effective_from, effective_to, metadata_json, source_system, source_ref,
              graph_version, is_active, updated_at
            ) VALUES (
              S.edge_id, S.src_node_id, S.dst_node_id, S.relationship_type,
              S.effective_from, S.effective_to, S.metadata_json, S.source_system, S.source_ref,
              S.graph_version, S.is_active, S.updated_at
            )
            """
            self._bq.query(
                merge_edges_sql,
                params=[bigquery.ScalarQueryParameter("payload", "STRING", edge_payload)],
                correlation_id=correlation_id,
                component="graph_sync_edges",
            )
            edges_count = len(edges)

            # Deactivate edges only for healthy authoritative sources in this sync snapshot
            sources_to_reconcile = (
                authoritative_sources
                if authoritative_sources is not None
                else ["catalog_governance_yaml", "gcp_data_lineage"]
            )
            if sources_to_reconcile:
                active_ids = [e.edge_id for e in edges]
                deactivate_sql = f"""
                UPDATE {self._tbl('kg_edges')}
                SET is_active = FALSE,
                    effective_to = CURRENT_TIMESTAMP(),
                    updated_at = CURRENT_TIMESTAMP()
                WHERE is_active = TRUE
                  AND source_system IN UNNEST(@sources)
                  AND NOT edge_id IN UNNEST(@active_ids)
                """
                self._bq.query(
                    deactivate_sql,
                    params=[
                        bigquery.ArrayQueryParameter("sources", "STRING", sources_to_reconcile),
                        bigquery.ArrayQueryParameter("active_ids", "STRING", active_ids),
                    ],
                    correlation_id=correlation_id,
                    component="graph_deactivate_stale_edges",
                )

        return nodes_count, edges_count

    def record_quality_issues(
        self, issues: list[KnowledgeQualityIssue], correlation_id: str
    ) -> int:
        if issues:
            payload = json.dumps(
                [
                    {
                        "issue_id": i.issue_id,
                        "issue_type": i.issue_type.value,
                        "entity_ref": i.entity_ref,
                        "severity": i.severity,
                        "description": i.description,
                        "source_system": i.source_system,
                        "graph_version": i.graph_version,
                        "detected_at": i.detected_at.astimezone(UTC).isoformat(),
                    }
                    for i in issues
                ]
            )
            sql = f"""
            MERGE {self._tbl('knowledge_quality_issues')} T
            USING (
              SELECT
                JSON_VALUE(item, '$.issue_id') AS issue_id,
                JSON_VALUE(item, '$.issue_type') AS issue_type,
                JSON_VALUE(item, '$.entity_ref') AS entity_ref,
                JSON_VALUE(item, '$.severity') AS severity,
                JSON_VALUE(item, '$.description') AS description,
                JSON_VALUE(item, '$.source_system') AS source_system,
                JSON_VALUE(item, '$.graph_version') AS graph_version,
                TIMESTAMP(JSON_VALUE(item, '$.detected_at')) AS detected_at
              FROM UNNEST(JSON_EXTRACT_ARRAY(@payload)) AS item
            ) S
            ON T.issue_id = S.issue_id
            WHEN MATCHED THEN UPDATE SET
              graph_version = S.graph_version,
              is_resolved = FALSE,
              resolved_at = NULL,
              detected_at = S.detected_at
            WHEN NOT MATCHED THEN INSERT (
              issue_id, issue_type, entity_ref, severity, description,
              source_system, graph_version, is_resolved, resolved_at, detected_at
            ) VALUES (
              S.issue_id, S.issue_type, S.entity_ref, S.severity, S.description,
              S.source_system, S.graph_version, FALSE, NULL, S.detected_at
            )
            """
            self._bq.query(
                sql,
                params=[bigquery.ScalarQueryParameter("payload", "STRING", payload)],
                correlation_id=correlation_id,
                component="graph_kqi",
            )

        active_ids = [i.issue_id for i in issues]
        if active_ids:
            resolve_sql = f"""
            UPDATE {self._tbl('knowledge_quality_issues')}
            SET is_resolved = TRUE,
                resolved_at = CURRENT_TIMESTAMP()
            WHERE COALESCE(is_resolved, FALSE) = FALSE
              AND NOT issue_id IN UNNEST(@active_ids)
            """
            resolve_params = [bigquery.ArrayQueryParameter("active_ids", "STRING", active_ids)]
        else:
            resolve_sql = f"""
            UPDATE {self._tbl('knowledge_quality_issues')}
            SET is_resolved = TRUE,
                resolved_at = CURRENT_TIMESTAMP()
            WHERE COALESCE(is_resolved, FALSE) = FALSE
            """
            resolve_params = []
        self._bq.query(
            resolve_sql,
            params=resolve_params,
            correlation_id=correlation_id,
            component="graph_kqi_resolve",
        )
        return len(issues)

    def list_quality_issues(
        self, limit: int = 100, include_resolved: bool = False
    ) -> list[KnowledgeQualityIssue]:
        where_clause = "" if include_resolved else "WHERE COALESCE(is_resolved, FALSE) = FALSE"
        sql = (
            f"SELECT * FROM {self._tbl('knowledge_quality_issues')} "
            f"{where_clause} ORDER BY detected_at DESC LIMIT @limit"
        )
        res = self._bq.query(
            sql,
            params=[bigquery.ScalarQueryParameter("limit", "INT64", limit)],
            component="graph_kqi_list",
        )
        return [
            KnowledgeQualityIssue(
                issue_id=r["issue_id"],
                issue_type=KnowledgeQualityIssueType(r["issue_type"]),
                entity_ref=r["entity_ref"],
                severity=r["severity"],
                description=r["description"],
                source_system=r["source_system"],
                graph_version=r["graph_version"],
                is_resolved=bool(r.get("is_resolved") or False),
                resolved_at=r.get("resolved_at"),
                detected_at=r["detected_at"],
            )
            for r in res.rows
        ]

    def verify_property_graph_neighbors(self, root_node_id: str) -> list[dict[str, Any]]:
        """Query native BigQuery Property Graph (connectedops_graph) for 1-hop verification."""
        ops_fqn = f"{self._settings.gcp_project_id}.{self._settings.bq_dataset_ops}"
        graph_fqn = f"`{ops_fqn}.connectedops_graph`"
        sql = f"""
        SELECT * FROM GRAPH_TABLE(
          {graph_fqn}
          MATCH (a:Asset {{node_id: @root_id}})-[r:Relationship]->(b:Asset)
          WHERE r.is_active = TRUE
          COLUMNS (
            a.node_id AS src, r.relationship_type AS rel,
            b.node_id AS dst, b.asset_type AS dst_type
          )
        )
        """
        res = self._bq.query(
            sql,
            params=[bigquery.ScalarQueryParameter("root_id", "STRING", root_node_id)],
            component="property_graph_verify",
        )
        return res.rows

    def traverse_shortest_paths_gql(
        self,
        *,
        root_node_id: str,
        direction: TraversalDirection,
        max_depth: int,
        correlation_id: str = "corr-gql",
    ) -> list[dict[str, Any]]:
        """Execute BigQuery GQL quantified ANY SHORTEST reachability query on connectedops_graph."""
        depth_bound = max(1, min(int(max_depth), 8))
        ops_fqn = f"{self._settings.gcp_project_id}.{self._settings.bq_dataset_ops}"
        graph_fqn = f"`{ops_fqn}.connectedops_graph`"
        if direction == TraversalDirection.DOWNSTREAM:
            pattern = (
                f"(a:Asset {{node_id: @root_id}})"
                f"-[e:Relationship WHERE e.is_active = TRUE]->{{1, {depth_bound}}}(b:Asset)"
            )
        else:
            pattern = (
                f"(a:Asset {{node_id: @root_id}})"
                f"<-[e:Relationship WHERE e.is_active = TRUE]-{{1, {depth_bound}}}(b:Asset)"
            )
        sql = f"""
        SELECT * FROM GRAPH_TABLE(
          {graph_fqn}
          MATCH ANY SHORTEST {pattern}
          WHERE a.node_id != b.node_id
          COLUMNS (
            b.node_id AS target_node_id,
            b.asset_type AS target_asset_type,
            b.display_name AS target_display_name,
            b.criticality AS target_criticality,
            ARRAY_LENGTH(e) AS hop_count
          )
        )
        ORDER BY hop_count ASC, target_node_id ASC
        """
        res = self._bq.query(
            sql,
            params=[bigquery.ScalarQueryParameter("root_id", "STRING", root_node_id)],
            correlation_id=correlation_id,
            component="property_graph_any_shortest",
        )
        return res.rows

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
        """Execute bounded cycle-safe recursive traversal returning deduplicated paths."""
        root_node = self.get_node(root_node_id)
        rel_values = [r.value for r in relationship_filters]
        sql = f"""
        WITH RECURSIVE walk AS (
          SELECT
            @root_node_id AS current_node,
            [@root_node_id] AS visited_nodes,
            ARRAY<STRUCT<
              edge_id STRING, src_node_id STRING, dst_node_id STRING,
              relationship_type STRING, source_system STRING, source_ref STRING
            >>[] AS path_edges,
            0 AS depth
          UNION ALL
          SELECT
            IF(@direction = 'DOWNSTREAM', e.dst_node_id, e.src_node_id) AS current_node,
            ARRAY_CONCAT(
              w.visited_nodes,
              [IF(@direction = 'DOWNSTREAM', e.dst_node_id, e.src_node_id)]
            ),
            ARRAY_CONCAT(
              w.path_edges,
              [STRUCT(
                e.edge_id, e.src_node_id, e.dst_node_id,
                e.relationship_type, e.source_system, e.source_ref
              )]
            ),
            w.depth + 1
          FROM walk w
          JOIN {self._tbl('kg_edges')} e
            ON e.is_active = TRUE
           AND (
             (@direction = 'DOWNSTREAM' AND e.src_node_id = w.current_node)
             OR (@direction = 'UPSTREAM' AND e.dst_node_id = w.current_node)
           )
          WHERE w.depth < @max_depth
            AND e.relationship_type IN UNNEST(@rel_types)
            AND NOT IF(
              @direction = 'DOWNSTREAM', e.dst_node_id, e.src_node_id
            ) IN UNNEST(w.visited_nodes)
        )
        SELECT
          w.depth,
          w.path_edges,
          n.node_id,
          n.asset_type,
          n.display_name,
          n.owner,
          n.criticality,
          n.classification,
          n.sla_target_json,
          n.metadata_json,
          n.source_system,
          n.source_ref,
          n.graph_version,
          n.updated_at
        FROM walk w
        JOIN {self._tbl('kg_nodes')} n
          ON n.node_id = w.current_node
        WHERE w.depth > 0
        ORDER BY w.depth ASC, n.node_id ASC
        LIMIT @max_rows
        """
        res = self._bq.query(
            sql,
            params=[
                bigquery.ScalarQueryParameter("root_node_id", "STRING", root_node_id),
                bigquery.ScalarQueryParameter("direction", "STRING", direction.value),
                bigquery.ScalarQueryParameter("max_depth", "INT64", max_depth),
                bigquery.ArrayQueryParameter("rel_types", "STRING", rel_values),
                bigquery.ScalarQueryParameter("max_rows", "INT64", max_rows),
            ],
            correlation_id=correlation_id,
            component="graph_traverse",
        )

        grouped_nodes: dict[str, CanonicalNode] = {}
        grouped_paths: dict[str, list[DependencyPath]] = defaultdict(list)

        for row in res.rows:
            node = _row_to_node(row)
            grouped_nodes[node.node_id] = node
            hops = [
                PathHop(
                    edge_id=h["edge_id"],
                    src_node_id=h["src_node_id"],
                    dst_node_id=h["dst_node_id"],
                    relationship_type=RelationshipType(h["relationship_type"]),
                    source_system=h["source_system"],
                    source_ref=h["source_ref"],
                )
                for h in row["path_edges"]
            ]
            grouped_paths[node.node_id].append(DependencyPath(depth=int(row["depth"]), hops=hops))

        entities: list[TraversedEntity] = []
        total_paths = 0
        for nid, node in grouped_nodes.items():
            paths = grouped_paths[nid]
            total_paths += len(paths)
            entities.append(
                TraversedEntity(
                    node=node,
                    min_depth=min(p.depth for p in paths),
                    paths=paths,
                    owner_available=bool(node.owner and node.owner != "UNKNOWN"),
                    criticality_available=node.criticality != Criticality.UNKNOWN,
                )
            )
        entities.sort(key=lambda e: (e.min_depth, e.node.node_id))

        graph_version = root_node.graph_version if root_node else self.get_latest_graph_version()
        return TraversalResult(
            metadata=TraversalMetadata(
                root_node_id=root_node_id,
                direction=direction,
                max_depth=max_depth,
                relationship_filters=relationship_filters,
                graph_version=graph_version,
                query_timestamp=datetime.now(UTC),
                total_unique_entities=len(entities),
                total_paths_returned=total_paths,
                bytes_billed=res.bytes_billed,
            ),
            root_node=root_node,
            entities=entities,
        )
