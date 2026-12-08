"""Cost-bounded, telemetry-instrumented BigQuery client wrapper."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

from google.cloud import bigquery

from connectedops.core.settings import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class QueryResult:
    """Typed wrapper around BigQuery rows plus billing/latency telemetry."""

    rows: list[dict[str, Any]]
    job_id: str
    bytes_billed: int
    duration_ms: float


class BigQueryExecutor:
    """Facade around google.cloud.bigquery.Client enforcing cost and label policies."""

    def __init__(self, settings: Settings, client: bigquery.Client | None = None):
        self._settings = settings
        self._client = client or bigquery.Client(
            project=settings.gcp_project_id,
            location=settings.bq_location,
        )

    @property
    def raw_client(self) -> bigquery.Client:
        return self._client

    def query(
        self,
        sql: str,
        *,
        params: list[bigquery.ScalarQueryParameter | bigquery.ArrayQueryParameter] | None = None,
        correlation_id: str = "corr-unbound",
        component: str = "api",
        max_bytes_billed: int | None = None,
    ) -> QueryResult:
        """Execute parameterized BigQuery SQL with maximum_bytes_billed guardrail."""
        start = time.perf_counter()
        job_config = bigquery.QueryJobConfig(
            query_parameters=params or [],
            maximum_bytes_billed=max_bytes_billed or self._settings.bq_max_bytes_interactive,
            labels={
                "correlation_id": correlation_id.lower().replace("_", "-")[:63],
                "component": component.lower().replace("_", "-")[:63],
            },
        )
        job = self._client.query(sql, job_config=job_config)
        iterator = job.result()
        rows = [dict(row.items()) for row in iterator]
        duration_ms = (time.perf_counter() - start) * 1000.0
        bytes_billed = int(job.total_bytes_billed or 0)
        logger.info(
            "bq_query job_id=%s bytes_billed=%d duration_ms=%.1f rows=%d",
            job.job_id,
            bytes_billed,
            duration_ms,
            len(rows),
        )
        return QueryResult(
            rows=rows,
            job_id=str(job.job_id),
            bytes_billed=bytes_billed,
            duration_ms=duration_ms,
        )
