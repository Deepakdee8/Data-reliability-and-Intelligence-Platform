"""Observer-pattern In-App Event Bus and GCP Pub/Sub pull adapter."""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
from collections import defaultdict

from google.cloud import pubsub_v1

from connectedops.core.settings import Settings
from connectedops.domain.signals import DomainEvent
from connectedops.ports.repositories import EventDispatcher, EventHandler

logger = logging.getLogger(__name__)


class InAppEventDispatcher:
    """Async Observer event bus supporting wildcard ('*') and typed subscriptions."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        self._subscribers[event_type].append(handler)

    async def publish(self, event: DomainEvent) -> None:
        handlers = [*self._subscribers.get(event.event_type, []), *self._subscribers.get("*", [])]
        for handler in handlers:
            result = handler(event)
            if inspect.isawaitable(result):
                await result


class PubSubEventDispatcher(InAppEventDispatcher):
    """Publishes events locally AND optionally to GCP Pub/Sub topic for async parity."""

    def __init__(self, settings: Settings):
        super().__init__()
        self._settings = settings
        self._publisher = pubsub_v1.PublisherClient()
        self._topic_path = self._publisher.topic_path(
            settings.gcp_project_id, settings.pubsub_topic_events
        )

    async def publish(self, event: DomainEvent) -> None:
        await super().publish(event)
        try:
            data = event.model_dump_json().encode("utf-8")
            future = self._publisher.publish(
                self._topic_path,
                data,
                correlation_id=event.correlation_id,
                event_type=event.event_type,
            )
            await asyncio.to_thread(future.result, 5.0)
        except Exception as exc:
            logger.warning("Pub/Sub publish degraded (local dispatch succeeded): %s", exc)


def create_event_dispatcher(settings: Settings) -> EventDispatcher:
    """Factory returning the configured EventDispatcher strategy."""
    if settings.event_bus_mode == "pubsub_pull" and settings.gcp_project_id:
        return PubSubEventDispatcher(settings)
    return InAppEventDispatcher()


def decode_pubsub_message(raw_bytes: bytes) -> DomainEvent:
    """Parse a Pub/Sub payload into a DomainEvent."""
    return DomainEvent.model_validate(json.loads(raw_bytes.decode("utf-8")))
