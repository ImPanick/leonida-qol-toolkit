"""Caller-driven ergonomic controls. No OS hooks or native input consumption."""
from __future__ import annotations

from dataclasses import dataclass

from .errors import ToolkitError
from .input import Press
from .models import Focus, identifier, integer


@dataclass(frozen=True)
class Binding:
    action: str
    controls: tuple[str, ...]
    contexts: frozenset[Focus]
    device: str = "keyboard"
    hold_ms: int = 0

    def __post_init__(self) -> None:
        identifier(self.action)
        if self.device not in {"keyboard", "controller"}:
            raise ToolkitError("binding_device", "Use keyboard or controller.")
        if not isinstance(self.controls, tuple) or not 1 <= len(self.controls) <= 3 or len(set(self.controls)) != len(self.controls):
            raise ToolkitError("binding_controls", "Provide 1–3 distinct chord controls.")
        for control in self.controls:
            identifier(control)
        if not isinstance(self.contexts, frozenset) or not self.contexts or not all(isinstance(c, Focus) and c is not Focus.OTHER for c in self.contexts):
            raise ToolkitError("binding_context", "Bindings need explicit game/ATM/outfit contexts.")
        integer(self.hold_ms, "hold milliseconds", 0, 5_000)

    def to_dict(self) -> dict[str, object]:
        return {"action": self.action, "controls": list(self.controls), "contexts": sorted(c.value for c in self.contexts),
                "device": self.device, "hold_ms": self.hold_ms}

    @classmethod
    def from_dict(cls, value: object) -> Binding:
        if not isinstance(value, dict) or set(value) != {"action", "controls", "contexts", "device", "hold_ms"}:
            raise ToolkitError("binding_schema", "Binding requires action, controls, contexts, device and hold_ms.")
        controls, contexts = value["controls"], value["contexts"]
        if not isinstance(controls, list) or not isinstance(contexts, list) or not all(isinstance(c, str) for c in contexts) or len(contexts) != len(set(contexts)):
            raise ToolkitError("binding_schema", "Controls/contexts must be lists without duplicate contexts.")
        try:
            return cls(value["action"], tuple(controls), frozenset(Focus(c) for c in contexts), value["device"], value["hold_ms"])
        except (ValueError, TypeError) as exc:
            if isinstance(exc, ToolkitError):
                raise
            raise ToolkitError("binding_schema", "Invalid binding value.") from exc


def validate_bindings(bindings: tuple[Binding, ...], reserved: tuple[Binding, ...] = ()) -> None:
    if not isinstance(bindings, tuple) or not isinstance(reserved, tuple) or len(bindings) > 32 or len(reserved) > 64:
        raise ToolkitError("bindings", "At most 32 bindings and 64 external reservations are allowed.")
    if not all(isinstance(b, Binding) for b in (*bindings, *reserved)) or len({b.action for b in bindings}) != len(bindings):
        raise ToolkitError("bindings", "Bindings must be typed with unique action names.")
    for index, first in enumerate(bindings):
        for second in (*bindings[index + 1:], *reserved):
            a, b = set(first.controls), set(second.controls)
            if first.device == second.device and first.contexts & second.contexts and (a <= b or b <= a):
                raise ToolkitError("binding_conflict", f"Overlapping chord/context: {first.action} and {second.action}.")


class ControlRouter:
    def __init__(self, bindings: tuple[Binding, ...], reserved: tuple[Binding, ...] = ()) -> None:
        validate_bindings(bindings, reserved)
        self.bindings, self.reserved = bindings, reserved
        self._pressed: dict[str, frozenset[str]] = {}
        self._focus = Focus.OTHER
        self._last_ms = -1
        self._started: dict[str, int] = {}
        self._fired: set[str] = set()
        self._blocked: set[str] = set()
        self._sequence = 0

    def remap(self, binding: Binding) -> None:
        if not isinstance(binding, Binding) or binding.action not in {b.action for b in self.bindings}:
            raise ToolkitError("binding_action", "Remap must refer to an existing action.")
        candidate = tuple(binding if b.action == binding.action else b for b in self.bindings)
        validate_bindings(candidate, self.reserved)
        self.bindings = candidate
        self._started.clear()
        self._fired.clear()
        self._blocked = {b.action for b in candidate if set(b.controls) & self._pressed.get(b.device, frozenset())}

    def sample(self, pressed: frozenset[str], *, focus: Focus, monotonic_ms: int, device: str = "keyboard") -> tuple[Press, ...]:
        integer(monotonic_ms, "input timestamp")
        if monotonic_ms < self._last_ms:
            raise ToolkitError("input_time", "Input timestamps cannot move backwards.")
        if not isinstance(pressed, frozenset) or len(pressed) > 64 or not isinstance(focus, Focus) or device not in {"keyboard", "controller"}:
            raise ToolkitError("input_sample", "Invalid bounded input sample.")
        for control in pressed:
            identifier(control)
        changed_focus = focus != self._focus
        first_sample = device not in self._pressed
        if changed_focus:
            self._started.clear()
            self._fired.clear()
            # Other device buttons held across the focus transition must release too.
            self._blocked.update(b.action for b in self.bindings if set(b.controls) & self._pressed.get(b.device, frozenset()))
        self._pressed[device] = pressed
        if changed_focus or first_sample:
            self._blocked.update(b.action for b in self.bindings if b.device == device and set(b.controls) & pressed)
        self._last_ms, self._focus = monotonic_ms, focus
        output = []
        for binding in self.bindings:
            if binding.device != device:
                continue
            chord = set(binding.controls)
            if not chord & pressed:
                self._blocked.discard(binding.action)
            if binding.action in self._blocked or focus not in binding.contexts or not chord <= pressed:
                self._started.pop(binding.action, None)
                self._fired.discard(binding.action)
                continue
            start = self._started.setdefault(binding.action, monotonic_ms)
            if binding.action not in self._fired and monotonic_ms - start >= binding.hold_ms:
                self._sequence += 1
                output.append(Press(binding.action, self._sequence))
                self._fired.add(binding.action)
        return tuple(output)
