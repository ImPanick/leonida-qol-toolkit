"""Character-bound presets and temporary, host-owned appearance leases."""
from __future__ import annotations

from .errors import OutcomeUnknown, ToolkitError
from .gate import Gate
from .models import Capability, Focus, OutfitChange, OutfitLease, OutfitPreview, OutfitSnapshot, Preset, RestoreResult, RestoreStatus, identifier, integer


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

    def snapshot(self, name: str) -> OutfitSnapshot:
        with self._gate.lock:
            context = self._gate.context(self._enabled, Capability.OUTFITS, Focus.OUTFITS)
            preset = self.capture(name)
            return OutfitSnapshot(name, context.identity, context.world, preset.outfit, context.revision)

    def preview_snapshot(self, snapshot: OutfitSnapshot) -> OutfitPreview:
        with self._gate.lock:
            context = self._gate.context(self._enabled, Capability.OUTFITS, Focus.OUTFITS)
            if not isinstance(snapshot, OutfitSnapshot) or (snapshot.identity, snapshot.world) != (context.identity, context.world):
                raise ToolkitError("snapshot_identity", "Snapshot belongs to another character/save generation or world version.")
            return self.preview(Preset(snapshot.name, snapshot.outfit))

    @staticmethod
    def changes(preview: OutfitPreview) -> tuple[OutfitChange, ...]:
        previous = {p.slot: p.item for p in preview.previous.pieces}
        return tuple(OutfitChange(piece.slot, previous[piece.slot], piece.item) for piece in preview.preset.outfit.pieces
                     if previous[piece.slot] != piece.item)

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
                if not isinstance(lease, OutfitLease) or lease.identity != preview.context.identity or lease.world != preview.context.world or lease.applied != preview.preset.outfit or lease.original != preview.previous:
                    raise OutcomeUnknown("Host returned an invalid appearance lease.")
                identifier(lease.token, "lease token")
                integer(lease.appearance_revision, "appearance revision", 1)
            except Exception as exc:
                self._uncertain = True
                raise OutcomeUnknown("Appearance outcome is unknown; host cleanup is required.") from exc
            self._leases[lease.token] = lease
            self._gate.emit("outfit.changed", operation_id, preview.context, "applied")
            return lease

    def restore(self, token: str) -> RestoreResult:
        with self._gate.lock:
            if self._gate.in_notification:
                raise ToolkitError("notification_reentry", "Time-jump observers cannot restore host appearances.")
            lease = self._leases.get(token)
            if lease is None:
                return RestoreResult(token, RestoreStatus.CLOSED)
            try:
                result = self._gate.runtime.restore_outfit(lease)
            except ToolkitError:
                raise
            except Exception as exc:
                self._uncertain = True
                raise OutcomeUnknown("Appearance restoration outcome unknown.") from exc
            if not isinstance(result, RestoreResult) or result.token != token or not isinstance(result.status, RestoreStatus):
                self._uncertain = True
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
