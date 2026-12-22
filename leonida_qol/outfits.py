"""Character-bound presets and temporary, host-owned appearance leases."""
from __future__ import annotations

from .errors import OutcomeUnknown, ToolkitError
from .gate import Gate
from .models import Capability, Focus, OutfitLease, OutfitPreview, Preset, RestoreResult, RestoreStatus, identifier, integer


class OutfitController:
    def __init__(self, gate: Gate, enabled: bool) -> None:
        self._gate, self._enabled = gate, enabled
        self._previews: dict[str, OutfitPreview] = {}
        self._leases: dict[str, OutfitLease] = {}
        self._uncertain = False

    def capture(self, name: str) -> Preset:
        with self._gate.lock:
            context = self._gate.context(self._enabled, Capability.OUTFITS, Focus.OUTFITS)
            outfit = self._gate.runtime.capture_outfit(context)
            self._gate.runtime.wardrobe(context).validate(outfit)
            return Preset(name, outfit)

    def preview(self, preset: Preset) -> OutfitPreview:
        with self._gate.lock:
            if self._uncertain:
                raise ToolkitError("outfit_uncertain", "Host must reconcile the prior appearance operation.")
            context = self._gate.context(self._enabled, Capability.OUTFITS, Focus.OUTFITS)
            self._gate.runtime.wardrobe(context).validate(preset.outfit)
            previous = self._gate.runtime.capture_outfit(context)
            preview = OutfitPreview(self._gate.next_id(), context, preset, previous)
            self._previews[preview.operation_id] = preview
            return preview

    def apply(self, operation_id: str) -> OutfitLease:
        with self._gate.lock:
            self._gate.context(self._enabled, Capability.OUTFITS, Focus.OUTFITS)
            if self._leases or self._uncertain:
                raise ToolkitError("outfit_active", "Restore or keep the current outfit before applying another.")
            if operation_id not in self._previews:
                raise ToolkitError("outfit_preview", "A fresh, unconsumed outfit preview is required.")
            preview = self._previews.pop(operation_id)
            try:
                lease = self._gate.runtime.apply_outfit(preview)
            except ToolkitError:
                raise
            except Exception as exc:
                self._uncertain = True
                raise OutcomeUnknown("Appearance outcome is unknown; host cleanup is required.") from exc
            try:
                if not isinstance(lease, OutfitLease) or lease.identity != preview.context.identity or lease.applied != preview.preset.outfit or lease.original != preview.previous:
                    raise OutcomeUnknown("Host returned an invalid appearance lease.")
                identifier(lease.token, "lease token")
                integer(lease.appearance_revision, "appearance revision", 1)
            except Exception as exc:
                self._uncertain = True
                raise OutcomeUnknown("Appearance outcome is unknown; host cleanup is required.") from exc
            self._leases[lease.token] = lease
            return lease

    def restore(self, token: str) -> RestoreResult:
        with self._gate.lock:
            if self._gate.in_notification:
                raise ToolkitError("notification_reentry", "Time-jump observers cannot restore host appearances.")
            lease = self._leases.get(token)
            if lease is None:
                return RestoreResult(token, RestoreStatus.CLOSED)
            result = self._gate.runtime.restore_outfit(lease)
            if not isinstance(result, RestoreResult) or result.token != token or not isinstance(result.status, RestoreStatus):
                raise OutcomeUnknown("Host returned an invalid restore result.")
            if result.status is not RestoreStatus.DEFERRED:
                del self._leases[token]
            return result

    def restore_all(self) -> tuple[RestoreResult, ...]:
        with self._gate.lock:
            return tuple(self.restore(token) for token in tuple(self._leases))

    def keep(self, token: str) -> None:
        """User explicitly accepts the applied outfit and relinquishes the undo lease."""
        with self._gate.lock:
            if self._gate.in_notification:
                raise ToolkitError("notification_reentry", "Time-jump observers cannot release host leases.")
            if token not in self._leases:
                raise ToolkitError("outfit_lease", "No active outfit lease has this token.")
            self._gate.runtime.release_outfit(self._leases[token])
            del self._leases[token]

    @property
    def pending_tokens(self) -> tuple[str, ...]:
        with self._gate.lock:
            return tuple(self._leases)

    @property
    def needs_reconciliation(self) -> bool:
        return self._uncertain
