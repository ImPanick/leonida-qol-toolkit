"""Portable edge detection only: no keyboard hooks or native input consumption."""
from __future__ import annotations

from dataclasses import dataclass

from .errors import ToolkitError
from .models import identifier


@dataclass(frozen=True)
class Press:
    action: str
    sequence: int


class InputRouter:
    """A host supplies all observations, including observations while unfocused."""

    def __init__(self, bindings: dict[str, str]) -> None:
        if not bindings or len(bindings) > 32:
            raise ToolkitError("bindings", "Provide between 1 and 32 bindings.")
        for action, control in bindings.items():
            identifier(action, "action")
            identifier(control, "control")
        if len(set(bindings.values())) != len(bindings):
            raise ToolkitError("binding_conflict", "Two actions cannot consume the same control.")
        self._bindings = dict(bindings)
        self._down = {control: False for control in bindings.values()}
        self._sequence = 0

    def observe(self, control: str, down: bool, *, focused: bool) -> Press | None:
        if type(down) is not bool or type(focused) is not bool or control not in self._down:
            raise ToolkitError("input", "Unknown control or non-boolean observation.")
        previous = self._down[control]
        self._down[control] = down
        if not focused or not down or previous:
            return None
        self._sequence += 1
        return Press(next(action for action, key in self._bindings.items() if key == control), self._sequence)
