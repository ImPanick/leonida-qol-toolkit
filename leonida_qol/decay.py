"""Scale one confirmed passive contribution; never write or invent a game stat."""
from __future__ import annotations

from collections import OrderedDict

from .config import ToolkitConfig
from .errors import ToolkitError
from .events import ContributionDelta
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
            fields = {Mechanic.RELATIONSHIP: ("relationships", "relationship"), Mechanic.WORKOUT: ("workout", "workout"),
                      Mechanic.HUNGER: ("hunger", "hunger"), Mechanic.FATIGUE: ("fatigue", "fatigue")}
            flag, setting = fields[event.mechanic]
            enabled = getattr(self._config.features, flag)
            capability = Capability.NEEDS if event.mechanic in {Mechanic.HUNGER, Mechanic.FATIGUE} else Capability.DECAY
            try:
                context = self._gate.context(enabled, capability, Focus.GAME)
            except ToolkitError as exc:
                return DecayDecision(event.event_id, event.baseline_units, 10_000, exc.code)
            if (event.identity, event.time_epoch, event.world) != (context.identity, context.time_epoch, context.world):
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
            multiplier = getattr(self._config, f"{setting}_bps")
            time_scale = getattr(self._config, f"{setting}_time_bps")
            units, carry = divmod(event.baseline_units * multiplier * time_scale + carry, 100_000_000)
            self._channels[key] = (event.sequence, carry)
            result = DecayDecision(event.event_id, units, multiplier, "scaled_passive_contribution", time_scale)
            self._events[event.event_id] = (event, result)
            if len(self._events) > self.MAX_EVENTS:
                self._events.popitem(last=False)
            return result

    def delta(self, event: DecayEvent) -> ContributionDelta:
        decision = self.evaluate(event)
        return ContributionDelta(event.event_id, event.identity, event.world, event.baseline_units, decision.units, event.source)
