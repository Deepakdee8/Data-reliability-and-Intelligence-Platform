"""Composition Root (Dependency Injection Container) for ConnectedOps."""

from __future__ import annotations

from functools import lru_cache

from connectedops.adapters.bigquery_client import BigQueryExecutor
from connectedops.adapters.bigquery_graph_repo import BigQueryGraphRepository
from connectedops.adapters.dataplex_adapter import DataplexCatalogAdapter
from connectedops.adapters.event_bus import create_event_dispatcher
from connectedops.adapters.lineage_adapter import DataLineageAdapter
from connectedops.core.settings import Settings, get_settings
from connectedops.ports.repositories import EventDispatcher
from connectedops.services.graph_service import GraphService


class AppContainer:
    """Wires concrete GCP adapters into deterministic domain services."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.bq_executor = BigQueryExecutor(settings)
        self.event_dispatcher: EventDispatcher = create_event_dispatcher(settings)
        self.graph_repo = BigQueryGraphRepository(settings, self.bq_executor)
        self.dataplex_adapter = DataplexCatalogAdapter(settings)
        self.lineage_adapter = DataLineageAdapter(settings)
        self.graph_service = GraphService(
            settings=settings,
            repo=self.graph_repo,
            catalog_source=self.dataplex_adapter,
            lineage_source=self.lineage_adapter,
            event_dispatcher=self.event_dispatcher,
        )


@lru_cache(maxsize=1)
def get_container() -> AppContainer:
    """Singleton container factory."""
    return AppContainer(get_settings())
