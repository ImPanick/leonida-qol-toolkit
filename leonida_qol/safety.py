"""Fail-closed policy checks, repeated atomically by a conforming host."""
from __future__ import annotations

from .errors import ToolkitError
from .models import Capability, Context, Focus, HostKind, Identity, Manifest, Mode, PROTOCOL_VERSION, WorldStamp, integer


def require_capability(manifest: Manifest, capability: Capability) -> None:
    if not isinstance(manifest, Manifest):
        raise ToolkitError("manifest", "A typed runtime manifest is required.")
    if type(manifest.protocol_version) is not int or manifest.protocol_version != PROTOCOL_VERSION:
        raise ToolkitError("protocol", "Unsupported runtime protocol version.")
    if not isinstance(manifest.kind, HostKind) or manifest.kind is HostKind.UNSUPPORTED:
        raise ToolkitError("unsupported_host", "No supported runtime is attached.")
    if not isinstance(manifest.capabilities, frozenset) or not all(isinstance(item, Capability) for item in manifest.capabilities) or capability not in manifest.capabilities:
        raise ToolkitError("capability", f"Runtime does not provide {capability.value}.")
    if manifest.kind is HostKind.NATIVE and (not isinstance(manifest.target_build, str) or not manifest.target_build
                                             or not isinstance(manifest.api_reference, str) or not manifest.api_reference.startswith("https://")):
        raise ToolkitError("native_evidence", "Native adapter must identify an exact build and supported API reference.")


def require_safe(context: Context, focus: Focus | None = None) -> None:
    if not isinstance(context, Context) or not isinstance(context.identity, Identity):
        raise ToolkitError("context", "A typed identity and context snapshot are required.")
    if context.mode is not Mode.OFFLINE_SINGLEPLAYER:
        raise ToolkitError("mode", "An explicitly offline single-player context is required.")
    if not isinstance(context.world, WorldStamp) or not context.world.supported:
        raise ToolkitError("unknown_world", "World/build/save schema is unknown or unsupported.")
    for field in ("mission", "cutscene", "threatened", "pursuit", "paused", "alive"):
        if type(getattr(context, field)) is not bool:
            raise ToolkitError("context", "Runtime supplied an unknown safety condition.")
    for field in ("revision", "scene_epoch", "time_epoch", "game_minutes"):
        integer(getattr(context, field), field)
    if not context.alive:
        raise ToolkitError("not_alive", "Action is unavailable while the character is not alive.")
    for field in ("mission", "cutscene", "threatened", "pursuit", "paused"):
        if getattr(context, field):
            raise ToolkitError(field, f"Action is unavailable during {field}.")
    if not isinstance(context.focus, Focus) or (focus is not None and context.focus is not focus):
        raise ToolkitError("focus", "The feature does not own the active input context.")


def require_world(manifest: Manifest, context: Context) -> None:
    if not isinstance(manifest.worlds, frozenset) or context.world not in manifest.worlds:
        raise ToolkitError("world_mismatch", "This exact world/build/save schema is not advertised by the runtime.")
    if manifest.kind is HostKind.NATIVE and manifest.target_build != context.world.build_id:
        raise ToolkitError("world_mismatch", "Native context build differs from the attested target build.")


def require_expected(actual: Context, expected: Context, focus: Focus, manifest: Manifest | None = None) -> None:
    require_safe(actual, focus)
    if manifest is not None:
        require_world(manifest, actual)
    if actual != expected:
        raise ToolkitError("stale_context", "Context changed; obtain a fresh preview or request.")


def require_parked(context: Context, stationary_ms: int = 5_000) -> None:
    require_safe(context, Focus.GAME)
    vehicle = context.vehicle
    if vehicle is None:
        raise ToolkitError("vehicle", "Rest requires a parked vehicle.")
    for name in ("parked", "safe_seat", "protected"):
        if type(getattr(vehicle, name)) is not bool:
            raise ToolkitError("vehicle", "Unknown vehicle safety condition.")
    integer(vehicle.speed_mm_per_second, "speed", 0, 1_000_000)
    integer(vehicle.stationary_ms, "stationary milliseconds", 0)
    integer(stationary_ms, "required stationarity", 5_000, 60_000)
    if not vehicle.parked or vehicle.speed_mm_per_second != 0 or vehicle.stationary_ms < stationary_ms:
        raise ToolkitError("moving_vehicle", f"Vehicle must be parked and stationary for at least {stationary_ms} milliseconds.")
    if not vehicle.safe_seat or vehicle.protected:
        raise ToolkitError("unsafe_vehicle", "This seat or protected vehicle cannot be used for rest.")
