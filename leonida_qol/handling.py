"""Session-owned, reversible handling composition. No global or game-file writes."""
from __future__ import annotations

from .errors import OutcomeUnknown, ToolkitError
from .gate import Gate
from .handling_models import HandlingBaseline, HandlingLease, HandlingPreview, HandlingProfile, HandlingSwitches, compose
from .models import Capability, Focus, RestoreResult, RestoreStatus, identifier, integer
from .safety import require_parked


class HandlingController:
    def __init__(self, gate: Gate, enabled: bool, profile: HandlingProfile, switches: HandlingSwitches) -> None:
        self._gate, self.enabled, self.profile, self.switches = gate, enabled, profile, switches
        self._previews: dict[str, HandlingPreview] = {}
        self._lease: HandlingLease | None = None
        self.needs_reconciliation = False

    def preview(self) -> HandlingPreview:
        with self._gate.lock:
            context = self._gate.context(self.enabled, Capability.HANDLING, Focus.GAME)
            require_parked(context)
            if self.needs_reconciliation or self._lease is not None:
                raise ToolkitError("handling_active", "Restore the current owned handling before changing its profile.")
            baseline = self._gate.runtime.read_handling(context)
            vehicle = context.vehicle
            if not isinstance(baseline, HandlingBaseline) or vehicle is None or (baseline.identity, baseline.world, baseline.vehicle_id, baseline.vehicle_generation, baseline.vehicle_class) != (context.identity, context.world, vehicle.vehicle_id, vehicle.generation, vehicle.vehicle_class):
                raise ToolkitError("handling_identity", "Handling baseline belongs to another vehicle, world or character.")
            proposed = compose(baseline, self.profile, self.switches)
            preview = HandlingPreview(self._gate.next_id(), context, baseline, proposed)
            self._previews[preview.operation_id] = preview
            return preview

    def apply(self, operation_id: str) -> HandlingLease:
        with self._gate.lock:
            self._gate.context(self.enabled, Capability.HANDLING, Focus.GAME)
            if self._lease is not None or self.needs_reconciliation:
                raise ToolkitError("handling_active", "Handling already owned or requires reconciliation.")
            preview = self._previews.pop(operation_id, None)
            if preview is None:
                raise ToolkitError("handling_preview", "A fresh handling preview is required.")
            try:
                lease = self._gate.runtime.apply_handling(preview)
            except ToolkitError:
                raise
            except Exception as exc:
                self.needs_reconciliation = True
                raise OutcomeUnknown("Handling outcome unknown; host cleanup required.") from exc
            try:
                if not isinstance(lease, HandlingLease) or lease.baseline != preview.baseline or lease.applied != preview.proposed:
                    raise OutcomeUnknown("Uncorrelated handling lease.")
                identifier(lease.token)
                integer(lease.revision, "handling lease revision", preview.baseline.revision + 1)
            except Exception as exc:
                self.needs_reconciliation = True
                raise OutcomeUnknown("Invalid handling lease; host cleanup required.") from exc
            self._lease = lease
            self._gate.emit("handling.changed", operation_id, preview.context, "applied")
            return lease

    def restore(self) -> RestoreResult | None:
        with self._gate.lock:
            if self._gate.in_notification:
                raise ToolkitError("notification_reentry", "Observers cannot restore vehicle handling.")
            if self._lease is None:
                return None
            try:
                result = self._gate.runtime.restore_handling(self._lease)
            except ToolkitError:
                raise
            except Exception as exc:
                self.needs_reconciliation = True
                raise OutcomeUnknown("Handling restoration outcome unknown.") from exc
            if not isinstance(result, RestoreResult) or result.token != self._lease.token or not isinstance(result.status, RestoreStatus):
                self.needs_reconciliation = True
                raise OutcomeUnknown("Invalid handling restore receipt.")
            if result.status is not RestoreStatus.DEFERRED:
                self._lease = None
            return result

    def disable(self) -> RestoreResult | None:
        with self._gate.lock:
            result = self.restore()
            if result is not None and result.status is RestoreStatus.DEFERRED:
                raise ToolkitError("handling_cleanup_pending", "Stop safely and restore before disabling handling.")
            self.enabled = False
            self._previews.clear()
            return result
