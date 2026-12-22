"""Composition root for independent feature controllers."""
from __future__ import annotations

from .atm import ATMController
from .config import ToolkitConfig
from .decay import DecayPolicy
from .errors import OutcomeUnknown, ToolkitError
from .gate import Gate
from .intents import IntentJournal
from .handling import HandlingController
from .models import Capability, RestoreResult
from .outfits import OutfitController
from .rest import RestController
from .runtime import Runtime
from .safety import require_capability


class Toolkit:
    def __init__(self, runtime: Runtime, config: ToolkitConfig | None = None, *, instance_id: str | None = None, intent_journal: IntentJournal | None = None) -> None:
        self.config = config if config is not None else ToolkitConfig()
        self.cleanup_errors: tuple[str, ...] = ()
        self._gate = Gate(runtime, instance_id)
        self.events = self._gate.events
        self.atm = ATMController(self._gate, self.config.features.atm, intent_journal)
        self.outfits = OutfitController(self._gate, self.config.features.outfits)
        self.handling = HandlingController(self._gate, self.config.features.handling, self.config.handling_profile, self.config.handling_components)
        self.decay = DecayPolicy(self._gate, self.config)
        self.rest = RestController(self._gate, self.config.features.rest, self.config.max_rest_minutes,
                                   self.config.rest_cooldown_minutes, self.config.rest_stationary_ms)
        self.rest.subscribe("toolkit-decay", self.decay.on_time_jump)

    def status(self) -> dict[str, object]:
        runtime = self._gate.runtime
        snapshot = runtime.snapshot()
        capabilities: dict[str, bool] = {}
        for capability in Capability:
            try:
                require_capability(runtime.manifest, capability)
                capabilities[capability.value] = True
            except ToolkitError:
                capabilities[capability.value] = False
        return {
            "adapter": runtime.manifest.adapter_id,
            "host_kind": runtime.manifest.kind.value,
            "mode": snapshot.mode.value,
            "native_adapter_included": False,
            "native_compatibility": "not_verified",
            "capabilities": capabilities,
            "configuration": self.config.to_dict(),
            "reconciliation_required": {
                "atm": self.atm.needs_reconciliation,
                "outfits": self.outfits.needs_reconciliation,
                "rest": self.rest.needs_reconciliation,
                "handling": self.handling.needs_reconciliation,
            },
            "pending_outfit_leases": list(self.outfits.pending_tokens),
            "world": {"id": snapshot.world.world_id, "build": snapshot.world.build_id,
                      "save_schema": snapshot.world.save_schema, "supported": snapshot.world.supported},
            "event_history_count": len(self.events.history),
            "observer_errors": list(self._gate.observer_errors),
            "handling_enabled": self.handling.enabled,
            "cleanup_errors": list(self.cleanup_errors),
            "closed": self._gate.closed,
        }

    def close(self) -> tuple[RestoreResult, ...]:
        """Try owned cleanup once. Deferred leases remain available for a safe retry."""
        with self._gate.lock:
            try:
                results, errors = [], []
                try:
                    results.extend(self.outfits.restore_all())
                except Exception:
                    errors.append("outfits")
                try:
                    handling = self.handling.restore()
                    if handling is not None:
                        results.append(handling)
                except Exception:
                    errors.append("handling")
                self.cleanup_errors = tuple(errors)
                if errors:
                    raise OutcomeUnknown("Cleanup incomplete for: " + ", ".join(errors) + "; host reconciliation is required.")
                return tuple(results)
            finally:
                self._gate.closed = True

    def __enter__(self) -> Toolkit:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
