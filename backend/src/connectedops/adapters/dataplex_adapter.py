"""Knowledge Catalog (Dataplex Universal Catalog) adapter mapping BigQuery assets."""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from google.cloud import dataplex_v1

from connectedops.core.exceptions import AdapterDegradedError
from connectedops.core.settings import Settings
from connectedops.domain.enums import AssetType, Criticality
from connectedops.domain.graph import CanonicalNode

logger = logging.getLogger(__name__)

_BQ_RESOURCE_RE = re.compile(
    r"projects/([^/]+)/datasets/([^/]+)/tables/([^/]+)$"
)
_CONTACTS_ASPECT_KEY = "dataplex-types.global.contacts"
_OVERVIEW_ASPECT_KEY = "dataplex-types.global.overview"


def parse_bq_dataset_table(resource_name: str) -> tuple[str, str] | None:
    """Extract (dataset, table) from a Dataplex entry resource path."""
    match = _BQ_RESOURCE_RE.search(resource_name)
    if not match:
        return None
    return match.group(2), match.group(3)


def extract_owner_from_aspects(aspects: Any) -> str | None:
    """Extract canonical owner/steward from Knowledge Catalog contacts aspect."""
    if not aspects:
        return None
    for key, aspect in aspects.items():
        if _CONTACTS_ASPECT_KEY in str(key):
            data = dict(aspect.data) if getattr(aspect, "data", None) else {}
            identities = data.get("identities") or []
            for person in identities:
                if isinstance(person, dict):
                    role = str(person.get("role", "")).lower()
                    ident = person.get("id") or person.get("name")
                    if ident and role in ("owner", "steward", "producer", ""):
                        return str(ident)
    return None


class DataplexCatalogAdapter:
    """Adapter querying Knowledge Catalog for BigQuery entries and optional aspects."""

    def __init__(
        self,
        settings: Settings,
        client: dataplex_v1.CatalogServiceClient | None = None,
        *,
        enrich_aspects: bool = True,
    ):
        self._settings = settings
        self._client = client
        self._enrich_aspects = enrich_aspects

    def _get_client(self) -> dataplex_v1.CatalogServiceClient:
        if self._client is None:
            self._client = dataplex_v1.CatalogServiceClient()
        return self._client

    def _fetch_entry_owner(self, entry_name: str) -> str | None:
        if not self._enrich_aspects or not entry_name:
            return None
        try:
            client = self._get_client()
            entry = client.get_entry(
                request=dataplex_v1.GetEntryRequest(
                    name=entry_name,
                    view=dataplex_v1.EntryView.CUSTOM,
                    aspect_types=[
                        "projects/dataplex-types/locations/global/aspectTypes/contacts",
                        "projects/dataplex-types/locations/global/aspectTypes/overview",
                    ],
                ),
                timeout=10.0,
            )
            return extract_owner_from_aspects(entry.aspects)
        except Exception as exc:
            logger.debug("Optional aspect lookup skipped for %s: %s", entry_name, exc)
            return None

    def fetch_dataset_nodes(
        self, datasets: list[str], graph_version: str, correlation_id: str
    ) -> list[CanonicalNode]:
        """Discover BigQuery table/view entries via scoped Knowledge Catalog search_entries."""
        project = self._settings.gcp_project_id
        allowed = set(datasets)
        nodes: dict[str, CanonicalNode] = {}

        try:
            client = self._get_client()
            request = dataplex_v1.SearchEntriesRequest(
                name=f"projects/{project}/locations/global",
                scope=f"projects/{project}",
                query="system=bigquery AND (type=table OR type=view)",
                page_size=100,
            )
            discovered: list[tuple[str, str, str, str, str, str]] = []
            for result in client.search_entries(request=request, timeout=15.0):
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
                discovered.append(
                    (
                        node_id,
                        dataset_name,
                        table_name,
                        display,
                        entry.name or "",
                        entry.name or resource,
                    )
                )

            owners_by_entry: dict[str, str | None] = {}
            if self._enrich_aspects and discovered:
                entry_names = [d[4] for d in discovered if d[4]]
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results = pool.map(self._fetch_entry_owner, entry_names)
                    owners_by_entry = dict(zip(entry_names, results, strict=True))

            for node_id, ds_name, tbl_name, display, entry_name, source_ref in discovered:
                nodes[node_id] = CanonicalNode(
                    node_id=node_id,
                    asset_type=AssetType.DATASET,
                    display_name=display,
                    owner=owners_by_entry.get(entry_name),
                    criticality=Criticality.UNKNOWN,
                    classification=None,
                    metadata_json={
                        "gcp_project": project,
                        "bq_dataset": ds_name,
                        "bq_table": tbl_name,
                        "bq_fqn": f"bigquery:{project}.{ds_name}.{tbl_name}",
                        "dataplex_entry_name": entry_name,
                        "correlation_id": correlation_id,
                    },
                    source_system="dataplex_universal_catalog",
                    source_ref=source_ref,
                    graph_version=graph_version,
                )
        except Exception as exc:
            logger.warning("Knowledge Catalog lookup degraded: %s", exc)
            raise AdapterDegradedError("dataplex", str(exc)) from exc

        return list(nodes.values())
