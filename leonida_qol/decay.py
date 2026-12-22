"""Scale one confirmed passive contribution; never write or invent a game stat."""
from __future__ import annotations

from collections import OrderedDict

from .config import ToolkitConfig
from .errors import ToolkitError
from .gate import Gate
from .models import Capability, DecayDecision, DecayEvent, DecaySource, Focus, Identity, Mechanic, TimeJump


class DecayPolicy:
    MAX_CHANNELS = 256
    MAX_EVENTS = 512

    def __init__(self, gate: Gate, config: ToolkitConfig) -> None:
        self._gate, self._config = gate, config
        self._epoch: tuple[Identity, int] | None = None
        self._channels: dict[tuple[Mechanic, str], tuple[int, int]] = {}
        self._events: OrderedDict[str, tuple[DecayEvent, DecayDecision]] = OrderedDict()

    def on_time_jump(self, jump: TimeJump) -> None:
        with self._gate.lock:
            self._epoch = (jump.identity, jump.time_epoch)
            self._channels.clear()
            self._events.clear()

    def evaluate(self, event: DecayEvent) -> DecayDecision:
        with self._gate.lock:
            # Scripted and unattributed contributions always retain their baseline.
            if event.source is not DecaySource.PASSIVE:
                return DecayDecision(event.event_id, event.baseline_units, 10_000, "source_passthrough")
            enabled = self._config.features.relationships if event.mechanic is Mechanic.RELATIONSHIP else self._config.features.workout
            try:
                context = self._gate.context(enabled, Capability.DECAY, Focus.GAME)
            except ToolkitError as exc:
                return DecayDecision(event.event_id, event.baseline_units, 10_000, exc.code)
            if (event.identity, event.time_epoch) != (context.identity, context.time_epoch):
                return DecayDecision(event.event_id, event.baseline_units, 10_000, "stale_event")
            if event.elapsed_game_seconds == 0:
                return DecayDecision(event.event_id, event.baseline_units, 10_000, "no_elapsed_game_time")
            epoch = (event.identity, event.time_epoch)
            if self._epoch != epoch:
                self._epoch = epoch
                self._channels.clear()
                self._events.clear()
            previous = self._events.get(event.event_id)
            if previous is not None:
                if previous[0] != event:
                    raise ToolkitError("event_collision", "A decay event ID was reused with different contents.")
                return previous[1]
            key = (event.mechanic, event.channel)
            if key not in self._channels and len(self._channels) >= self.MAX_CHANNELS:
                return DecayDecision(event.event_id, event.baseline_units, 10_000, "channel_limit")
            sequence, carry = self._channels.get(key, (0, 0))
            if event.sequence <= sequence:
                return DecayDecision(event.event_id, event.baseline_units, 10_000, "out_of_order")
            multiplier = self._config.relationship_bps if event.mechanic is Mechanic.RELATIONSHIP else self._config.workout_bps
            units, carry = divmod(event.baseline_units * multiplier + carry, 10_000)
            self._channels[key] = (event.sequence, carry)
            result = DecayDecision(event.event_id, units, multiplier, "scaled_passive_contribution")
            self._events[event.event_id] = (event, result)
            if len(self._events) > self.MAX_EVENTS:
                self._events.popitem(last=False)
            return result
