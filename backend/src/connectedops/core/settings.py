"""Validated application settings loaded via Singleton cache."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    """Centralized configuration for ConnectedOps services and GCP adapters."""

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gcp_project_id: str = ""
    gcp_region: str = "us-central1"
    bq_location: str = "us-central1"
    gcs_bucket: str = ""

    bq_dataset_raw: str = "olist_raw"
    bq_dataset_curated: str = "olist_curated"
    bq_dataset_products: str = "olist_products"
    bq_dataset_ops: str = "connectedops_ops"

    vertex_gemini_model: str = "gemini-2.5-pro"

    auth_mode: str = "local_header"
    event_bus_mode: str = "in_app"
    pubsub_topic_events: str = "connectedops-events"
    pubsub_sub_events: str = "connectedops-events-local-sub"
    runbook_retriever_mode: str = "gcs_bq"
    action_adapter_mode: str = "local"

    bq_max_bytes_interactive: int = 1_073_741_824
    bq_max_bytes_elt: int = 10_737_418_240
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    log_level: str = "INFO"

    @property
    def config_dir(self) -> Path:
        return REPO_ROOT / "config"

    @property
    def medallion_datasets(self) -> list[str]:
        return [self.bq_dataset_raw, self.bq_dataset_curated, self.bq_dataset_products]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
