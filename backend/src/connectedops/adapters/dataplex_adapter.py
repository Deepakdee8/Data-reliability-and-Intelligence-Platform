"""Dataplex Universal Catalog adapter mapping BigQuery tables to CanonicalNodes."""

from __future__ import annotations

import logging
import re

from google.cloud import dataplex_v1

from connectedops.core.exceptions import AdapterDegradedError
from connectedops.core.settings import Settings
from connectedops.domain.enums import AssetType, Criticality
from connectedops.domain.graph import CanonicalNode

logger = logging.getLogger(__name__)

_BQ_RESOURCE_RE = re.compile(
    r"projects/([^/]+)/datasets/([^/]+)/tables/([^/]+)$"
)


def parse_bq_dataset_table(resource_name: str) -> tuple[str, str] | None:
    """Extract (dataset, table) from a Dataplex entry resource path."""
    match = _BQ_RESOURCE_RE.search(resource_name)
    if not match:
        return None
    return match.group(2), match.group(3)


class DataplexCatalogAdapter:
    """Adapter querying Dataplex Universal Catalog for BigQuery dataset/table metadata."""

    def __init__(
        self,
        settings: Settings,
        client: dataplex_v1.CatalogServiceClient | None = None,
    ):
        self._settings = settings
        self._client = client

    def _get_client(self) -> dataplex_v1.CatalogServiceClient:
        if self._client is None:
            self._client = dataplex_v1.CatalogServiceClient()
        return self._client

    def fetch_dataset_nodes(
        self, datasets: list[str], graph_version: str, correlation_id: str
    ) -> list[CanonicalNode]:
        """Discover BigQuery table entries via Dataplex Catalog search_entries."""
        project = self._settings.gcp_project_id
        allowed = set(datasets)
        nodes: dict[str, CanonicalNode] = {}

        try:
            client = self._get_client()
            parent = f"projects/{project}/locations/global"
            query = f"system=BIGQUERY projectid={project}"
            request = dataplex_v1.SearchEntriesRequest(
                name=parent,
                query=query,
                page_size=100,
            )
            for result in client.search_entries(request=request):
                entry = result.dataplex_entry
                resource = entry.entry_source.resource if entry.entry_source else ""
                parsed = parse_bq_dataset_table(resource)
                if not parsed:
                    continue
                dataset_name, table_name = parsed
                if dataset_name not in allowed:
                    continue
                node_id = f"dataset://bq/{dataset_name}/{table_name}"
                display = (
                    entry.entry_source.display_name
                    if entry.entry_source and entry.entry_source.display_name
                    else f"{dataset_name}.{table_name}"
                )
                nodes[node_id] = CanonicalNode(
                    node_id=node_id,
                    asset_type=AssetType.DATASET,
                    display_name=display,
                    owner=None,
                    criticality=Criticality.UNKNOWN,
                    classification=None,
                    metadata_json={
                        "gcp_project": project,
                        "bq_dataset": dataset_name,
                        "bq_table": table_name,
                        "dataplex_entry_name": entry.name,
                        "correlation_id": correlation_id,
                    },
                    source_system="dataplex_universal_catalog",
                    source_ref=entry.name or resource,
                    graph_version=graph_version,
                )
        except Exception as exc:
            logger.warning("Dataplex Catalog lookup degraded: %s", exc)
            raise AdapterDegradedError("dataplex", str(exc)) from exc

        return list(nodes.values())
