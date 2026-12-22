"""Strict, versioned configuration. Feature switches always default to off."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

from .errors import ToolkitError
from .controls import Binding, validate_bindings
from .handling_models import HandlingProfile, HandlingSwitches
from .jsonio import decode
from .models import integer


@dataclass(frozen=True)
class FeatureToggles:
    atm: bool = False
    relationships: bool = False
    workout: bool = False
    rest: bool = False
    outfits: bool = False
    hunger: bool = False
    fatigue: bool = False
    handling: bool = False

    def __post_init__(self) -> None:
        if any(type(value) is not bool for value in asdict(self).values()):
            raise ToolkitError("invalid_config", "Feature switches must be true or false.")


@dataclass(frozen=True)
class ToolkitConfig:
    features: FeatureToggles = field(default_factory=FeatureToggles)
    relationship_bps: int = 10_000
    workout_bps: int = 10_000
    max_rest_minutes: int = 480
    relationship_time_bps: int = 10_000
    workout_time_bps: int = 10_000
    rest_cooldown_minutes: int = 30
    rest_stationary_ms: int = 5_000
    controls: tuple[Binding, ...] = ()
    hunger_bps: int = 10_000
    fatigue_bps: int = 10_000
    hunger_time_bps: int = 10_000
    fatigue_time_bps: int = 10_000
    handling_profile: HandlingProfile = field(default_factory=HandlingProfile)
    handling_components: HandlingSwitches = field(default_factory=HandlingSwitches)

    def __post_init__(self) -> None:
        if not isinstance(self.features, FeatureToggles):
            raise ToolkitError("invalid_config", "A typed feature configuration is required.")
        integer(self.relationship_bps, "relationship_bps", 2_500, 20_000)
        integer(self.workout_bps, "workout_bps", 2_500, 20_000)
        integer(self.max_rest_minutes, "max_rest_minutes", 15, 480)
        for name in ("relationship_time_bps", "workout_time_bps", "hunger_bps", "fatigue_bps", "hunger_time_bps", "fatigue_time_bps"):
            integer(getattr(self, name), name, 2_500, 20_000)
        for name in ("relationship", "workout", "hunger", "fatigue"):
            product = getattr(self, f"{name}_bps") * getattr(self, f"{name}_time_bps")
            if not 25_000_000 <= product <= 200_000_000:
                raise ToolkitError("combined_multiplier", "Combined contribution/time multiplier must stay within 0.25–2.0.")
        integer(self.rest_cooldown_minutes, "rest_cooldown_minutes", 0, 1_440)
        integer(self.rest_stationary_ms, "rest_stationary_ms", 5_000, 60_000)
        validate_bindings(self.controls)
        if not isinstance(self.handling_profile, HandlingProfile) or not isinstance(self.handling_components, HandlingSwitches):
            raise ToolkitError("handling_config", "Typed handling policy and component switches required.")
        if self.max_rest_minutes % 15:
            raise ToolkitError("invalid_config", "Rest limit must be a multiple of 15 minutes.")

    def to_dict(self) -> dict[str, object]:
        value = asdict(self)
        value["controls"] = [b.to_dict() for b in self.controls]
        value["handling_profile"] = {**self.handling_profile.to_dict(), "class_scales": [asdict(c) for c in self.handling_profile.class_scales]}
        return {"schema_version": 2, **value}

    @classmethod
    def from_dict(cls, value: object) -> ToolkitConfig:
        legacy = {"schema_version", "features", "relationship_bps", "workout_bps", "max_rest_minutes"}
        expected = legacy | {"relationship_time_bps", "workout_time_bps", "rest_cooldown_minutes", "rest_stationary_ms", "controls",
                             "hunger_bps", "fatigue_bps", "hunger_time_bps", "fatigue_time_bps", "handling_profile", "handling_components"}
        if not isinstance(value, dict) or set(value) - expected:
            raise ToolkitError("invalid_config", "Unknown configuration keys or non-object configuration.")
        if type(value.get("schema_version")) is not int or value["schema_version"] not in {1, 2}:
            raise ToolkitError("config_version", "Only configuration schemas 1 (legacy) and 2 are supported.")
        if value["schema_version"] == 1 and set(value) - legacy:
            raise ToolkitError("invalid_config", "Schema 2 options need an explicit schema_version 2.")
        flags = value.get("features", {})
        if not isinstance(flags, dict) or set(flags) - set(FeatureToggles.__dataclass_fields__):
            raise ToolkitError("invalid_config", "Unknown feature switches.")
        controls = value.get("controls", [])
        if not isinstance(controls, list) or len(controls) > 32:
            raise ToolkitError("bindings", "Controls must be a list of at most 32 bindings.")
        components = value.get("handling_components", {})
        if not isinstance(components, dict) or set(components) - set(HandlingSwitches.__dataclass_fields__):
            raise ToolkitError("handling_config", "Unknown handling component switches.")
        return cls(
            features=FeatureToggles(**flags),
            relationship_bps=value.get("relationship_bps", 10_000),
            workout_bps=value.get("workout_bps", 10_000),
            max_rest_minutes=value.get("max_rest_minutes", 480),
            relationship_time_bps=value.get("relationship_time_bps", 10_000),
            workout_time_bps=value.get("workout_time_bps", 10_000),
            rest_cooldown_minutes=value.get("rest_cooldown_minutes", 30),
            rest_stationary_ms=value.get("rest_stationary_ms", 5_000),
            controls=tuple(Binding.from_dict(b) for b in controls),
            hunger_bps=value.get("hunger_bps", 10_000), fatigue_bps=value.get("fatigue_bps", 10_000),
            hunger_time_bps=value.get("hunger_time_bps", 10_000), fatigue_time_bps=value.get("fatigue_time_bps", 10_000),
            handling_profile=HandlingProfile.from_dict(value["handling_profile"]) if "handling_profile" in value else HandlingProfile(),
            handling_components=HandlingSwitches(**components),
        )

    @classmethod
    def load(cls, path: Path) -> ToolkitConfig:
        try:
            if path.stat().st_size > 65_536:
                raise ToolkitError("config_size", "Configuration exceeds 64 KiB.")
            with path.open("r", encoding="utf-8") as handle:
                text = handle.read(65_537)
            value = decode(text, maximum_bytes=65_536)
            if isinstance(value, dict) and "workspace_version" in value:
                from .config_editor import ConfigWorkspace
                return ConfigWorkspace.from_dict(value).effective()
            return cls.from_dict(value)
        except (OSError, UnicodeError) as exc:
            raise ToolkitError("config_read", f"Cannot read configuration: {exc}") from exc

    @classmethod
    def preset(cls, name: str) -> ToolkitConfig:
        if name in {"original", "custom", "baseline"}:
            return cls()
        if name == "balanced":
            return cls(relationship_bps=7_500, workout_bps=7_500, hunger_bps=7_500, fatigue_bps=7_500)
        if name in {"free_roam", "gentle"}:
            return cls(relationship_bps=5_000, workout_bps=5_000, hunger_bps=5_000, fatigue_bps=5_000, rest_cooldown_minutes=15)
        if name == "deliberate":
            return cls(max_rest_minutes=120, rest_cooldown_minutes=90, rest_stationary_ms=15_000)
        raise ToolkitError("config_preset", "Choose original, balanced, free_roam or custom.")

    def patch(self, changes: dict[str, object]) -> ToolkitConfig:
        if not isinstance(changes, dict) or "schema_version" in changes:
            raise ToolkitError("config_patch", "Patch fields without changing the configuration schema.")
        candidate = self.to_dict()
        candidate.update(changes)
        return self.from_dict(candidate)
