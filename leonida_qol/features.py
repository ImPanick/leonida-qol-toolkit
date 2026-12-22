"""Honest portable/native capability catalogue; candidates cannot trigger actions."""
from __future__ import annotations

from .config import ToolkitConfig
from .errors import ToolkitError
from .models import Capability
from .runtime import Runtime
from .safety import require_capability, require_safe, require_world


def feature_matrix(runtime: Runtime, config: ToolkitConfig) -> list[dict[str, object]]:
    implemented = (("atm", Capability.ATM_EXACT), ("outfits", Capability.OUTFITS), ("rest", Capability.REST),
                   ("relationships", Capability.DECAY), ("workout", Capability.DECAY),
                   ("hunger", Capability.NEEDS), ("fatigue", Capability.NEEDS), ("handling", Capability.HANDLING))
    output = []
    output.append({"feature": "accessibility_controls", "portable_logic": True, "enabled": bool(config.controls),
                   "runtime_reason": "portable_chord_hold_focus_policy_only", "native_verified": False})
    for name, capability in implemented:
        reason = "available"
        try:
            require_capability(runtime.manifest, capability)
            context = runtime.snapshot()
            require_safe(context)
            require_world(runtime.manifest, context)
        except ToolkitError as exc:
            reason = exc.code
        output.append({"feature": name, "portable_logic": True, "enabled": getattr(config.features, name),
                       "capability": capability.value, "runtime_reason": reason, "native_verified": False})
    for name, dependency in (
        ("flexible_save", "Supported save/checkpoint API preserving mission/progression rules"),
        ("travel_hud", "Scoped HUD/navigation ownership without replacing another map mod"),
        ("owned_weapon_loadouts", "Verified owned/unlocked weapon inventory and mission protection"),
        ("fuel_preferences", "Confirmed fuel mechanic and supported per-vehicle contribution API"),
        ("camera_preferences", "Scoped reversible camera API and accessibility validation"),
        ("interaction_prompts", "Supported input/prompt API preserving critical interactions"),
        ("shop_convenience", "Supported owned inventory/price/transaction API without economy exploits"),
        ("replay_bookmarks", "Supported non-progressing bookmark/replay API; no progression skip"),
        ("inventory_friction", "Supported owned inventory and protected item attribution"),
        ("phone_notifications", "Supported critical/story/noncritical notification attribution"),
    ):
        output.append({"feature": name, "portable_logic": False, "enabled": False, "runtime_reason": "candidate_no_supported_api",
                       "dependency": dependency, "native_verified": False})
    return output
