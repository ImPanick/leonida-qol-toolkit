"""Bounded vehicle rest and finite time-jump notifications."""
from __future__ import annotations

from collections.abc import Callable

from .errors import OutcomeUnknown, ToolkitError
from .gate import Gate
from .models import Capability, Focus, RestRequest, RestResult, TimeJump, identifier, integer
from .safety import require_parked


class RestController:
    def __init__(self, gate: Gate, enabled: bool, maximum_minutes: int) -> None:
        self._gate, self._enabled, self._maximum = gate, enabled, maximum_minutes
        self._observers: dict[str, Callable[[TimeJump], None]] = {}
        self._uncertain = False

    @property
    def needs_reconciliation(self) -> bool:
        return self._uncertain

    def subscribe(self, name: str, observer: Callable[[TimeJump], None]) -> None:
        with self._gate.lock:
            identifier(name, "observer")
            if name in self._observers or len(self._observers) >= 16 or not callable(observer):
                raise ToolkitError("observer", "Observers must be unique, callable, and limited to 16.")
            self._observers[name] = observer

    def unsubscribe(self, name: str) -> None:
        with self._gate.lock:
            self._observers.pop(name, None)

    def rest(self, minutes: int) -> RestResult:
        with self._gate.lock:
            if self._uncertain:
                raise ToolkitError("rest_uncertain", "Host reconciliation is required before another time advance.")
            context = self._gate.context(self._enabled, Capability.REST, Focus.GAME)
            require_parked(context)
            integer(minutes, "rest minutes", 15, self._maximum)
            if minutes % 15:
                raise ToolkitError("rest_increment", "Rest uses 15-minute increments.")
            request = RestRequest(self._gate.next_id(), context, minutes)
            try:
                jump = self._gate.runtime.advance_time(request)
            except ToolkitError:
                raise
            except Exception as exc:
                self._uncertain = True
                raise OutcomeUnknown("Time-advance outcome is unknown; automatic retry is blocked.") from exc
            try:
                if not isinstance(jump, TimeJump) or jump.operation_id != request.operation_id or jump.identity != context.identity or jump.before_minutes != context.game_minutes or jump.after_minutes != context.game_minutes + minutes:
                    raise OutcomeUnknown("Host returned an invalid time-jump receipt.")
                integer(jump.before_minutes, "time before rest")
                integer(jump.after_minutes, "time after rest")
                integer(jump.time_epoch, "time epoch", context.time_epoch + 1)
            except Exception as exc:
                self._uncertain = True
                raise OutcomeUnknown("Time-advance receipt is invalid; automatic retry is blocked.") from exc
            errors: list[str] = []
            self._gate.in_notification = True
            try:
                for name, observer in tuple(self._observers.items()):
                    try:
                        observer(jump)
                    except Exception:
                        errors.append(name)
            finally:
                self._gate.in_notification = False
            return RestResult(jump, tuple(errors))
