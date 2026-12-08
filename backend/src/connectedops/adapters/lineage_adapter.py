"""GCP Data Lineage API adapter extracting BigQuery table-to-table lineage."""

from __future__ import annotations

import hashlib
import logging
import re

from google.cloud import datacatalog_lineage_v1

from connectedops.core.exceptions import AdapterDegradedError
from connectedops.core.settings import Settings
from connectedops.domain.enums import RelationshipType
from connectedops.domain.graph import CanonicalEdge

logger = logging.getLogger(__name__)

_BQ_FQN_RE = re.compile(r"^bigquery:([^.]+)\.([^.]+)\.([^.]+)$")


def parse_lineage_fqn(fqn: str) -> tuple[str, str, str] | None:
    """Parse 'bigquery:<project>.<dataset>.<table>' into tuple."""
    match = _BQ_FQN_RE.match(fqn.strip())
    if not match:
        return None
    return match.group(1), match.group(2), match.group(3)


def make_edge_id(src: str, rel: str, dst: str, source_system: str) -> str:
    """Compute deterministic SHA-256 edge ID for idempotent upserts."""
    raw = f"{src}|{rel}|{dst}|{source_system}".encode()
    return hashlib.sha256(raw).hexdigest()[:32]


class DataLineageAdapter:
    """Queries GCP Data Lineage API for BigQuery SQL table lineage links."""

    def __init__(
        self,
        settings: Settings,
        client: datacatalog_lineage_v1.LineageClient | None = None,
    ):
        self._settings = settings
        self._client = client

    def _get_client(self) -> datacatalog_lineage_v1.LineageClient:
        if self._client is None:
            self._client = datacatalog_lineage_v1.LineageClient()
        return self._client

    def fetch_table_lineage_edges(
        self, datasets: list[str], graph_version: str, correlation_id: str
    ) -> list[CanonicalEdge]:
        """Fetch table->table lineage links for Medallion targets via Data Lineage API."""
        project = self._settings.gcp_project_id
        parent = f"projects/{project}/locations/{self._settings.bq_location}"
        allowed = set(datasets)
        edges: dict[str, CanonicalEdge] = {}

        target_tables = [
            (self._settings.bq_dataset_curated, "customer_master"),
            (self._settings.bq_dataset_curated, "order_facts"),
            (self._settings.bq_dataset_curated, "seller_performance"),
            (self._settings.bq_dataset_curated, "product_catalog"),
            (self._settings.bq_dataset_products, "customer360"),
            (self._settings.bq_dataset_products, "commercial_analytics"),
            (self._settings.bq_dataset_products, "delivery_sla_mart"),
        ]

        try:
            client = self._get_client()
            for ds, tbl in target_tables:
                if ds not in allowed:
                    continue
                fqn = f"bigquery:{project}.{ds}.{tbl}"
                request = datacatalog_lineage_v1.SearchLinksRequest(
                    parent=parent,
                    target=datacatalog_lineage_v1.EntityReference(fully_qualified_name=fqn),
                    page_size=100,
                )
                for link in client.search_links(request=request):
                    src_parsed = parse_lineage_fqn(link.source.fully_qualified_name)
                    dst_parsed = parse_lineage_fqn(link.target.fully_qualified_name)
                    if not src_parsed or not dst_parsed:
                        continue
                    _, src_ds, src_tbl = src_parsed
                    _, dst_ds, dst_tbl = dst_parsed
                    if src_ds not in allowed or dst_ds not in allowed:
                        continue
                    src_id = f"dataset://bq/{src_ds}/{src_tbl}"
                    dst_id = f"dataset://bq/{dst_ds}/{dst_tbl}"
                    edge_id = make_edge_id(
                        src_id, RelationshipType.FEEDS.value, dst_id, "gcp_data_lineage"
                    )
                    edges[edge_id] = CanonicalEdge(
                        edge_id=edge_id,
                        src_node_id=src_id,
                        dst_node_id=dst_id,
                        relationship_type=RelationshipType.FEEDS,
                        source_system="gcp_data_lineage",
                        source_ref=link.name or f"{fqn}@{correlation_id}",
                        graph_version=graph_version,
                        is_active=True,
                    )
        except Exception as exc:
            logger.warning("Data Lineage API lookup degraded: %s", exc)
            raise AdapterDegradedError("data_lineage", str(exc)) from exc

        return list(edges.values())
