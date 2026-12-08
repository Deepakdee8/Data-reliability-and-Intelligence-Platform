"""Normalized event and operational signal domain contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from connectedops.domain.enums import SignalType


class DomainEvent(BaseModel):
    """Event dispatched across in-app Observer bus or Pub/Sub."""

    event_id: str
    event_type: str
    correlation_id: str
    canonical_entity_id: str
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source_system: str
    payload: dict[str, Any] = Field(default_factory=dict)


class OperationalSignal(BaseModel):
    """Canonical operational signal with mandatory provenance fields (PRD DO-01 AC2)."""

    signal_id: str
    correlation_id: str
    signal_type: SignalType
    canonical_entity_id: str
    severity: str
    state: str
    occurred_at: datetime
    source_system: str
    source_ref: str
    evidence_uri: str
    summary: str
    payload_json: dict[str, Any] = Field(default_factory=dict)
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
