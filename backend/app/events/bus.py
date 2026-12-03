"""In-process domain event bus with subscriber idempotency tracking."""

from collections import defaultdict
from collections.abc import Callable
from typing import Protocol
from uuid import UUID

from app.core.logging import get_logger
from app.events.schemas import DomainEvent

logger = get_logger(__name__)

EventHandler = Callable[[DomainEvent], None]


class EventBusProtocol(Protocol):
    """Contract for publishing and subscribing to internal domain events."""

    def subscribe(self, event_name: str, handler_name: str, handler: EventHandler) -> None:
        """Register an idempotent handler for an event name."""

    def publish(self, event: DomainEvent) -> None:
        """Dispatch an event synchronously to registered subscribers."""


class InProcessEventBus:
    """Simple, testable in-process event dispatcher for the modular monolith."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[tuple[str, EventHandler]]] = defaultdict(list)
        self._processed: set[tuple[UUID, str]] = set()

    def subscribe(self, event_name: str, handler_name: str, handler: EventHandler) -> None:
        existing_names = {name for name, _ in self._subscribers[event_name]}
        if handler_name not in existing_names:
            self._subscribers[event_name].append((handler_name, handler))

    def publish(self, event: DomainEvent) -> None:
        for handler_name, handler in self._subscribers.get(event.event_name, []):
            key = (event.event_id, handler_name)
            if key in self._processed:
                continue
            self._processed.add(key)
            logger.info(
                "Dispatching event=%s event_id=%s handler=%s",
                event.event_name,
                event.event_id,
                handler_name,
            )
            handler(event)

    def clear(self) -> None:
        """Reset handlers and processed set (intended for isolated test runs)."""
        self._subscribers.clear()
        self._processed.clear()


_default_event_bus = InProcessEventBus()


def get_event_bus() -> InProcessEventBus:
    """Return the singleton in-process event bus."""
    return _default_event_bus
