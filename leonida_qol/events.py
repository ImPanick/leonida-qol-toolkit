"""Bounded portable event metadata and exact owned-contribution deltas."""
from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from threading import RLock

from .errors import ToolkitError
from .models import DecaySource, Identity, WorldStamp, identifier, integer


@dataclass(frozen=True)
class ContributionDelta:
    event_id: str
    identity: Identity
    world: WorldStamp
    baseline_units: int
    adjusted_units: int
    source: DecaySource
    schema_version: int = 1

    def __post_init__(self) -> None:
        identifier(self.event_id)
        integer(self.baseline_units, "baseline", 0, 1_000_000_000)
        integer(self.adjusted_units, "adjusted", 0, self.baseline_units * 2)
        if self.schema_version != 1 or type(self.schema_version) is not int:
            raise ToolkitError("delta_version", "Unknown contribution delta version.")
        if not isinstance(self.identity, Identity) or not isinstance(self.world, WorldStamp) or not isinstance(self.source, DecaySource):
            raise ToolkitError("delta", "Typed delta identity/world/source required.")
        if self.source is not DecaySource.PASSIVE and self.adjusted_units != self.baseline_units:
            raise ToolkitError("delta_source", "Story and unknown-source contributions cannot be adjusted.")

    @property
    def owned_difference(self) -> int:
        return self.adjusted_units - self.baseline_units


@dataclass(frozen=True)
class DomainEvent:
    sequence: int
    topic: str
    operation_id: str
    identity: Identity
    world: WorldStamp
    outcome: str
    schema_version: int = 1

    def __post_init__(self) -> None:
        integer(self.sequence, "event sequence", 1)
        for value in (self.topic, self.operation_id, self.outcome):
            identifier(value)
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ToolkitError("event_version", "Unknown domain event version.")
        if not isinstance(self.identity, Identity) or not isinstance(self.world, WorldStamp):
            raise ToolkitError("event", "Typed event identity and world required.")


class EventBus:
    """Metadata only; caller holds action guard while dispatching. No payload bag."""

    def __init__(self, history_limit: int = 128) -> None:
        integer(history_limit, "history limit", 0, 512)
        self._history: deque[DomainEvent] = deque(maxlen=history_limit)
        self._observers: dict[str, tuple[frozenset[str], Callable[[DomainEvent], None]]] = {}
        self._lock = RLock()
        self._dispatching = False
        self._sequence = 0

    def subscribe(self, name: str, topics: frozenset[str], callback: Callable[[DomainEvent], None]) -> None:
        identifier(name)
        if not isinstance(topics, frozenset) or not topics or len(topics) > 16 or not callable(callback):
            raise ToolkitError("event_observer", "Provide 1–16 topics and a callable.")
        for topic in topics:
            identifier(topic)
        with self._lock:
            if name in self._observers or len(self._observers) >= 16:
                raise ToolkitError("event_observer", "At most 16 unique event subscribers are allowed.")
            self._observers[name] = (topics, callback)

    def unsubscribe(self, name: str) -> None:
        with self._lock:
            self._observers.pop(name, None)

    def publish(self, topic: str, operation_id: str, identity: Identity, world: WorldStamp, outcome: str) -> tuple[str, ...]:
        with self._lock:
            if self._dispatching:
                raise ToolkitError("event_reentry", "Recursive event publication is blocked.")
            event = DomainEvent(self._sequence + 1, topic, operation_id, identity, world, outcome)
            self._sequence += 1
            self._history.append(event)
            observers = tuple(self._observers.items())
            self._dispatching = True
        errors = []
        try:
            for name, (topics, callback) in observers:
                if topic in topics:
                    try:
                        callback(event)
                    except Exception:
                        errors.append(name)
        finally:
            with self._lock:
                self._dispatching = False
        return tuple(errors)

    @property
    def history(self) -> tuple[DomainEvent, ...]:
        with self._lock:
            return tuple(self._history)
