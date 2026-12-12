"""GCP Data Lineage API adapter extracting BigQuery, GCS, and Process lineage."""

from __future__ import annotations

import hashlib
import logging
import re
import time
from datetime import UTC, datetime

from google.api_core.exceptions import DeadlineExceeded, ServiceUnavailable
from google.cloud import datacatalog_lineage_v1
from google.protobuf.struct_pb2 import Struct

from connectedops.core.exceptions import AdapterDegradedError
from connectedops.core.settings import Settings
from connectedops.domain.enums import RelationshipType
from connectedops.domain.graph import CanonicalEdge

logger = logging.getLogger(__name__)

_BQ_FQN_RE = re.compile(r"^bigquery:([^.]+)\.([^.]+)\.([^.]+)$")
_GCS_FQN_RE = re.compile(r"^gcs:([^/]+)(?:/(.*))?$")


def parse_lineage_fqn(fqn: str, allowed_datasets: set[str]) -> str | None:
    """Convert a Data Lineage FQN ('bigquery:...' or 'gcs:...') into a canonical node URN."""
    cleaned = fqn.strip()
    bq_match = _BQ_FQN_RE.match(cleaned)
    if bq_match:
        _, dataset, table = bq_match.groups()
        if dataset in allowed_datasets:
            return f"dataset://bq/{dataset}/{table}"
        return None

    gcs_match = _GCS_FQN_RE.match(cleaned)
    if gcs_match:
        bucket = gcs_match.group(1)
        return f"resource://gcs/{bucket}"

    return None


def make_edge_id(src: str, rel: str, dst: str, source_system: str) -> str:
    """Compute deterministic SHA-256 edge ID for idempotent upserts."""
    raw = f"{src}|{rel}|{dst}|{source_system}".encode()
    return hashlib.sha256(raw).hexdigest()[:32]


class DataLineageAdapter:
    """Queries GCP Data Lineage API for BigQuery/GCS links and associated Processes."""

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

    def _default_target_fqns(self, datasets: list[str]) -> list[str]:
        project = self._settings.gcp_project_id
        defaults = [
            (self._settings.bq_dataset_raw, "customers"),
            (self._settings.bq_dataset_raw, "orders"),
            (self._settings.bq_dataset_curated, "customer_master"),
            (self._settings.bq_dataset_curated, "order_facts"),
            (self._settings.bq_dataset_curated, "seller_performance"),
            (self._settings.bq_dataset_curated, "product_catalog"),
            (self._settings.bq_dataset_products, "customer360"),
            (self._settings.bq_dataset_products, "commercial_analytics"),
            (self._settings.bq_dataset_products, "delivery_sla_mart"),
        ]
        allowed = set(datasets)
        return [f"bigquery:{project}.{ds}.{tbl}" for ds, tbl in defaults if ds in allowed]

    def _resolve_link_processes(
        self,
        client: datacatalog_lineage_v1.LineageClient,
        parent: str,
        link_names: list[str],
    ) -> dict[str, list[str]]:
        """Map Data Lineage link names -> associated process resource names (batch <= 100)."""
        link_to_processes: dict[str, list[str]] = {}
        for idx in range(0, len(link_names), 100):
            batch = link_names[idx : idx + 100]
            try:
                req = datacatalog_lineage_v1.BatchSearchLinkProcessesRequest(
                    parent=parent, links=batch
                )
                for proc_links in client.batch_search_link_processes(request=req, timeout=15.0):
                    for link_ref in proc_links.links:
                        link_to_processes.setdefault(link_ref.link, []).append(
                            proc_links.process
                        )
            except Exception as exc:
                logger.debug("Process lookup skipped for lineage batch: %s", exc)
        return link_to_processes

    def fetch_table_lineage_edges(
        self,
        datasets: list[str],
        graph_version: str,
        correlation_id: str,
        *,
        target_fqns: list[str] | None = None,
    ) -> list[CanonicalEdge]:
        """Fetch BigQuery & GCS lineage links plus process metadata via Data Lineage API."""
        project = self._settings.gcp_project_id
        parent = f"projects/{project}/locations/{self._settings.bq_location}"
        allowed = set(datasets)
        fqns = target_fqns or self._default_target_fqns(datasets)
        raw_links: list[tuple[str, str, str, str]] = []

        try:
            client = self._get_client()
            for fqn in fqns:
                request = datacatalog_lineage_v1.SearchLinksRequest(
                    parent=parent,
                    target=datacatalog_lineage_v1.EntityReference(fully_qualified_name=fqn),
                    page_size=100,
                )
                links_for_fqn = []
                for attempt in range(3):
                    try:
                        links_for_fqn = list(client.search_links(request=request, timeout=15.0))
                        break
                    except (ServiceUnavailable, DeadlineExceeded):
                        if attempt == 2:
                            raise
                        time.sleep(0.5 * (attempt + 1))

                for link in links_for_fqn:
                    src_id = parse_lineage_fqn(link.source.fully_qualified_name, allowed)
                    dst_id = parse_lineage_fqn(link.target.fully_qualified_name, allowed)
                    if not src_id or not dst_id:
                        continue
                    raw_links.append((link.name or f"{fqn}@{correlation_id}", src_id, dst_id, fqn))

            link_names = [item[0] for item in raw_links if "/links/" in item[0]]
            link_processes = (
                self._resolve_link_processes(client, parent, link_names) if link_names else {}
            )

            edges: dict[str, CanonicalEdge] = {}
            for link_name, src_id, dst_id, target_fqn in raw_links:
                edge_id = make_edge_id(
                    src_id, RelationshipType.FEEDS.value, dst_id, "gcp_data_lineage"
                )
                procs = link_processes.get(link_name, [])
                edges[edge_id] = CanonicalEdge(
                    edge_id=edge_id,
                    src_node_id=src_id,
                    dst_node_id=dst_id,
                    relationship_type=RelationshipType.FEEDS,
                    metadata_json={
                        "lineage_processes": procs,
                        "target_fqn": target_fqn,
                    },
                    source_system="gcp_data_lineage",
                    source_ref=link_name,
                    graph_version=graph_version,
                    is_active=True,
                )
        except Exception as exc:
            logger.warning("Data Lineage API lookup degraded: %s", exc)
            raise AdapterDegradedError("data_lineage", str(exc)) from exc

        return list(edges.values())

    def emit_openlineage_run_event(
        self,
        *,
        run_id: str,
        job_name: str,
        event_type: str,
        inputs: list[str],
        outputs: list[str],
        correlation_id: str,
    ) -> str | None:
        """Emit an OpenLineage v1 event (START | COMPLETE | FAIL) to GCP Data Lineage API."""
        project = self._settings.gcp_project_id
        parent = f"projects/{project}/locations/{self._settings.bq_location}"
        ol_struct = Struct()
        ol_struct.update(
            {
                "eventType": event_type,
                "eventTime": datetime.now(UTC).isoformat(),
                "run": {
                    "runId": run_id,
                    "facets": {
                        "connectedops": {
                            "_producer": "https://connectedops.local/elt_runner",
                            "_schemaURL": "https://openlineage.io/spec/1-0-5/OpenLineage.json",
                            "correlationId": correlation_id,
                        }
                    },
                },
                "job": {"namespace": f"connectedops://{project}", "name": job_name},
                "inputs": [{"namespace": "bigquery", "name": fqn} for fqn in inputs],
                "outputs": [{"namespace": "bigquery", "name": fqn} for fqn in outputs],
                "producer": "https://connectedops.local/elt_runner",
            }
        )
        try:
            client = self._get_client()
            resp = client.process_open_lineage_run_event(
                request=datacatalog_lineage_v1.ProcessOpenLineageRunEventRequest(
                    parent=parent,
                    open_lineage=ol_struct,
                ),
                timeout=10.0,
            )
            return resp.process
        except Exception as exc:
            logger.warning("OpenLineage emit degraded for %s: %s", job_name, exc)
            return None
