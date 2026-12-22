"""Reversible preset starting points with explicit, persistent fine-grained overrides."""
from __future__ import annotations

from dataclasses import dataclass
import json

from .config import ToolkitConfig
from .errors import ToolkitError
from .handling_models import HandlingProfile
from .jsonio import decode

PRESETS = ("original", "balanced", "free_roam", "custom")
HANDLING_PRESETS = ("stock", "arcade", "balanced", "realistic", "custom")


def leaves(value: dict[str, object], prefix: str = "") -> dict[str, object]:
    output = {}
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict):
            output.update(leaves(item, path))
        else:
            output[path] = item
    return output


def assign(value: dict[str, object], path: str, item: object) -> None:
    parts = path.split(".")
    current = value
    for part in parts[:-1]:
        if part not in current or not isinstance(current[part], dict):
            raise ToolkitError("config_path", "Unknown configuration path.")
        current = current[part]
    if parts[-1] not in current or isinstance(current[parts[-1]], dict) or path == "schema_version":
        raise ToolkitError("config_path", "Use a recognized individual setting path.")
    current[parts[-1]] = item


@dataclass(frozen=True)
class ConfigWorkspace:
    selected_preset: str = "original"
    selected_handling_preset: str = "stock"
    overrides: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if self.selected_preset not in PRESETS or self.selected_handling_preset not in HANDLING_PRESETS:
            raise ToolkitError("config_preset", "Unknown policy or handling starting point.")
        if not isinstance(self.overrides, tuple) or len(self.overrides) > 128:
            raise ToolkitError("config_overrides", "At most 128 explicit setting overrides are supported.")
        if not all(isinstance(pair, tuple) and len(pair) == 2 and all(isinstance(v, str) for v in pair) for pair in self.overrides):
            raise ToolkitError("config_overrides", "Typed immutable override pairs required.")
        if len({key for key, _ in self.overrides}) != len(self.overrides):
            raise ToolkitError("config_overrides", "Override paths must be unique.")

    def baseline(self) -> ToolkitConfig:
        config = ToolkitConfig.preset(self.selected_preset)
        return config.patch({"handling_profile": {**HandlingProfile.named(self.selected_handling_preset).to_dict(), "class_scales": []}})

    def effective(self) -> ToolkitConfig:
        value = self.baseline().to_dict()
        for path, encoded in self.overrides:
            assign(value, path, decode(encoded, maximum_bytes=32_768))
        # Stock is a starting point: individual numeric edits transparently diverge
        # into a custom effective profile while retaining the selected stock preset.
        profile = value["handling_profile"]
        if profile["name"] == "stock" and profile != self.baseline().to_dict()["handling_profile"]:
            profile["name"] = "custom"
        return ToolkitConfig.from_dict(value)

    def set(self, path: str, value: object) -> ConfigWorkspace:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
        overrides = dict(self.overrides)
        overrides[path] = encoded
        candidate = ConfigWorkspace(self.selected_preset, self.selected_handling_preset, tuple(sorted(overrides.items())))
        candidate.effective()
        return candidate

    def select(self, name: str | None = None, handling: str | None = None) -> ConfigWorkspace:
        candidate = ConfigWorkspace(name if name is not None else self.selected_preset,
                                    handling if handling is not None else self.selected_handling_preset, self.overrides)
        candidate.effective()
        return candidate

    def reset(self, feature: str = "all") -> ConfigWorkspace:
        groups = {
            "atm": ("features.atm",), "outfits": ("features.outfits",), "controls": ("controls",),
            "rest": ("features.rest", "max_rest_minutes", "rest_cooldown_minutes", "rest_stationary_ms"),
            "relationships": ("features.relationships", "relationship_bps", "relationship_time_bps"),
            "workout": ("features.workout", "workout_bps", "workout_time_bps"),
            "hunger": ("features.hunger", "hunger_bps", "hunger_time_bps"),
            "fatigue": ("features.fatigue", "fatigue_bps", "fatigue_time_bps"),
            "handling": ("features.handling", "handling_profile.", "handling_components."),
        }
        if feature == "all":
            return ConfigWorkspace(self.selected_preset, self.selected_handling_preset)
        if feature not in groups:
            raise ToolkitError("config_feature", "Unknown feature reset scope.")
        paths = groups[feature]
        retained = tuple((path, value) for path, value in self.overrides if not any(path.startswith(p) if p.endswith(".") else path == p for p in paths))
        candidate = ConfigWorkspace(self.selected_preset, self.selected_handling_preset, retained)
        candidate.effective()
        return candidate

    def to_dict(self) -> dict[str, object]:
        baseline = leaves(self.baseline().to_dict())
        effective = self.effective().to_dict()
        actual = leaves(effective)
        return {"workspace_version": 1, "selected_preset": self.selected_preset,
                "selected_handling_preset": self.selected_handling_preset,
                "overrides": {path: decode(value) for path, value in self.overrides},
                "divergence": sorted(path for path in actual if actual[path] != baseline.get(path)),
                "effective_config": effective}

    @classmethod
    def from_dict(cls, value: object) -> ConfigWorkspace:
        required = {"workspace_version", "selected_preset", "selected_handling_preset", "overrides"}
        if not isinstance(value, dict) or not required <= set(value) or set(value) - required - {"effective_config", "divergence"}:
            raise ToolkitError("workspace_schema", "Invalid configuration workspace shape.")
        if type(value["workspace_version"]) is not int or value["workspace_version"] != 1 or not isinstance(value["overrides"], dict):
            raise ToolkitError("workspace_version", "Only workspace version 1 is supported.")
        candidate = cls(value["selected_preset"], value["selected_handling_preset"],
                        tuple(sorted((key, json.dumps(item, ensure_ascii=False, allow_nan=False)) for key, item in value["overrides"].items())))
        canonical = candidate.to_dict()
        for key in ("effective_config", "divergence"):
            if key in value and json.dumps(value[key], sort_keys=True, ensure_ascii=False, allow_nan=False) != json.dumps(canonical[key], sort_keys=True, ensure_ascii=False, allow_nan=False):
                raise ToolkitError("workspace_preview", "Saved effective configuration/divergence does not match its overrides.")
        return candidate

    @classmethod
    def from_config(cls, config: ToolkitConfig) -> ConfigWorkspace:
        baseline = leaves(ToolkitConfig().to_dict())
        overrides = tuple(sorted((key, json.dumps(value, ensure_ascii=False)) for key, value in leaves(config.to_dict()).items()
                                 if value != baseline.get(key)))
        candidate = cls(overrides=overrides)
        if candidate.effective() != config:
            raise ToolkitError("workspace_conversion", "Configuration cannot be converted without changing its effective values.")
        return candidate
