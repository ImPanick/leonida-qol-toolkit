"""Strict, versioned configuration. Feature switches always default to off."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

from .errors import ToolkitError
from .jsonio import decode
from .models import integer


@dataclass(frozen=True)
class FeatureToggles:
    atm: bool = False
    relationships: bool = False
    workout: bool = False
    rest: bool = False
    outfits: bool = False

    def __post_init__(self) -> None:
        if any(type(value) is not bool for value in asdict(self).values()):
            raise ToolkitError("invalid_config", "Feature switches must be true or false.")


@dataclass(frozen=True)
class ToolkitConfig:
    features: FeatureToggles = field(default_factory=FeatureToggles)
    relationship_bps: int = 10_000
    workout_bps: int = 10_000
    max_rest_minutes: int = 480

    def __post_init__(self) -> None:
        if not isinstance(self.features, FeatureToggles):
            raise ToolkitError("invalid_config", "A typed feature configuration is required.")
        integer(self.relationship_bps, "relationship_bps", 2_500, 20_000)
        integer(self.workout_bps, "workout_bps", 2_500, 20_000)
        integer(self.max_rest_minutes, "max_rest_minutes", 15, 480)
        if self.max_rest_minutes % 15:
            raise ToolkitError("invalid_config", "Rest limit must be a multiple of 15 minutes.")

    def to_dict(self) -> dict[str, object]:
        return {"schema_version": 1, **asdict(self)}

    @classmethod
    def from_dict(cls, value: object) -> ToolkitConfig:
        expected = {"schema_version", "features", "relationship_bps", "workout_bps", "max_rest_minutes"}
        if not isinstance(value, dict) or set(value) - expected:
            raise ToolkitError("invalid_config", "Unknown configuration keys or non-object configuration.")
        if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
            raise ToolkitError("config_version", "Only configuration schema_version 1 is supported.")
        flags = value.get("features", {})
        if not isinstance(flags, dict) or set(flags) - set(FeatureToggles.__dataclass_fields__):
            raise ToolkitError("invalid_config", "Unknown feature switches.")
        return cls(
            features=FeatureToggles(**flags),
            relationship_bps=value.get("relationship_bps", 10_000),
            workout_bps=value.get("workout_bps", 10_000),
            max_rest_minutes=value.get("max_rest_minutes", 480),
        )

    @classmethod
    def load(cls, path: Path) -> ToolkitConfig:
        try:
            if path.stat().st_size > 65_536:
                raise ToolkitError("config_size", "Configuration exceeds 64 KiB.")
            return cls.from_dict(decode(path.read_text(encoding="utf-8"), maximum_bytes=65_536))
        except (OSError, UnicodeError) as exc:
            raise ToolkitError("config_read", f"Cannot read configuration: {exc}") from exc
