"""Composition root for independent feature controllers."""
from __future__ import annotations

from .atm import ATMController
from .config import ToolkitConfig
from .decay import DecayPolicy
from .errors import ToolkitError
from .gate import Gate
from .models import Capability, RestoreResult
from .outfits import OutfitController
from .rest import RestController
from .runtime import Runtime
from .safety import require_capability


class Toolkit:
    def __init__(self, runtime: Runtime, config: ToolkitConfig | None = None, *, instance_id: str | None = None) -> None:
        self.config = config if config is not None else ToolkitConfig()
        self._gate = Gate(runtime, instance_id)
        self.atm = ATMController(self._gate, self.config.features.atm)
        self.outfits = OutfitController(self._gate, self.config.features.outfits)
        self.decay = DecayPolicy(self._gate, self.config)
        self.rest = RestController(self._gate, self.config.features.rest, self.config.max_rest_minutes)
        self.rest.subscribe("toolkit-decay", self.decay.on_time_jump)

    def status(self) -> dict[str, object]:
        runtime = self._gate.runtime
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
            "mode": runtime.snapshot().mode.value,
            "native_adapter_included": False,
            "native_compatibility": "not_verified",
            "capabilities": capabilities,
            "configuration": self.config.to_dict(),
            "reconciliation_required": {
                "atm": self.atm.needs_reconciliation,
                "outfits": self.outfits.needs_reconciliation,
                "rest": self.rest.needs_reconciliation,
            },
            "pending_outfit_leases": list(self.outfits.pending_tokens),
            "closed": self._gate.closed,
        }

    def close(self) -> tuple[RestoreResult, ...]:
        """Try owned cleanup once. Deferred leases remain available for a safe retry."""
        with self._gate.lock:
            try:
                return self.outfits.restore_all()
            finally:
                self._gate.closed = True

    def __enter__(self) -> Toolkit:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
