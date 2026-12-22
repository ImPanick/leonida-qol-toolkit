"""Bounded vehicle rest and finite time-jump notifications."""
from __future__ import annotations

from collections.abc import Callable

from .errors import OutcomeUnknown, ToolkitError
from .gate import Gate
from .models import Capability, Context, Focus, RestRequest, RestResult, TimeJump, identifier, integer
from .safety import require_parked


class RestController:
    def __init__(self, gate: Gate, enabled: bool, maximum_minutes: int, cooldown_minutes: int = 30, stationary_ms: int = 5_000) -> None:
        self._gate, self._enabled, self._maximum = gate, enabled, maximum_minutes
        self._observers: dict[str, Callable[[TimeJump], None]] = {}
        self._uncertain = False
        self._cooldown, self._stationary = cooldown_minutes, stationary_ms
        self._last_rest: dict[tuple[object, object], int] = {}
        self._plans: dict[str, RestRequest] = {}
        self._results: dict[str, RestResult] = {}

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

    def cooldown_remaining(self, context: Context | None = None) -> int:
        with self._gate.lock:
            context = context if context is not None else self._gate.runtime.snapshot()
            last = self._last_rest.get((context.identity, context.world))
            return 0 if last is None else max(0, last + self._cooldown - context.game_minutes)

    def plan(self, minutes: int) -> RestRequest:
        with self._gate.lock:
            if self._uncertain:
                raise ToolkitError("rest_uncertain", "Host reconciliation is required before another time advance.")
            context = self._gate.context(self._enabled, Capability.REST, Focus.GAME)
            require_parked(context, self._stationary)
            if self.cooldown_remaining(context):
                raise ToolkitError("rest_cooldown", "Rest requires more naturally elapsed game time after the previous rest.")
            integer(minutes, "rest minutes", 15, self._maximum)
            if minutes % 15:
                raise ToolkitError("rest_increment", "Rest uses 15-minute increments.")
            request = RestRequest(self._gate.next_id(), context, minutes)
            self._plans[request.operation_id] = request
            self._gate.emit("rest.intent", request.operation_id, context, "planned")
            return request

    def cancel(self, operation_id: str) -> None:
        with self._gate.lock:
            request = self._plans.pop(operation_id, None)
            if request is None:
                raise ToolkitError("rest_plan", "No pending rest plan has this ID.")
            self._gate.emit("rest.intent", operation_id, request.context, "cancelled")

    def rest(self, minutes: int) -> RestResult:
        return self.confirm(self.plan(minutes).operation_id)

    def confirm(self, operation_id: str) -> RestResult:
        with self._gate.lock:
            if operation_id in self._results:
                return self._results[operation_id]
            if self._uncertain:
                raise ToolkitError("rest_uncertain", "Host reconciliation is required before another time advance.")
            context = self._gate.context(self._enabled, Capability.REST, Focus.GAME)
            require_parked(context, self._stationary)
            if self.cooldown_remaining(context):
                raise ToolkitError("rest_cooldown", "Rest is cooling down in game time.")
            request = self._plans.pop(operation_id, None)
            if request is None:
                raise ToolkitError("rest_plan", "A fresh unconsumed rest plan is required.")
            try:
                jump = self._gate.runtime.advance_time(request)
            except ToolkitError:
                raise
            except Exception as exc:
                self._uncertain = True
                raise OutcomeUnknown("Time-advance outcome is unknown; automatic retry is blocked.") from exc
            try:
                if not isinstance(jump, TimeJump) or jump.operation_id != request.operation_id or jump.identity != request.context.identity or jump.before_minutes != request.context.game_minutes or jump.after_minutes != request.context.game_minutes + request.minutes:
                    raise OutcomeUnknown("Host returned an invalid time-jump receipt.")
                integer(jump.before_minutes, "time before rest")
                integer(jump.after_minutes, "time after rest")
                integer(jump.time_epoch, "time epoch", context.time_epoch + 1)
            except Exception as exc:
                self._uncertain = True
                raise OutcomeUnknown("Time-advance receipt is invalid; automatic retry is blocked.") from exc
            errors: list[str] = []
            self._last_rest[(request.context.identity, request.context.world)] = jump.after_minutes
            self._gate.in_notification = True
            try:
                for name, observer in tuple(self._observers.items()):
                    try:
                        observer(jump)
                    except Exception:
                        errors.append(name)
            finally:
                self._gate.in_notification = False
            self._gate.emit("rest.intent", operation_id, request.context, "applied")
            result = RestResult(jump, tuple(errors) + self._gate.observer_errors)
            self._results[operation_id] = result
            return result
