"""Abstract handling settings; values have adapter-defined units, not game constants."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields

from .errors import ToolkitError
from .models import Context, Identity, WorldStamp, identifier, integer


@dataclass(frozen=True)
class HandlingValues:
    steering_response: int = 10_000
    speed_sensitivity: int = 10_000
    grip: int = 10_000
    braking: int = 10_000
    suspension: int = 10_000
    damping: int = 10_000
    body_roll: int = 10_000
    weight_transfer: int = 10_000

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            integer(value, name, 1, 1_000_000_000)


@dataclass(frozen=True)
class HandlingSwitches:
    steering_response: bool = True
    speed_sensitivity: bool = True
    grip: bool = True
    braking: bool = True
    suspension: bool = True
    damping: bool = True
    body_roll: bool = True
    weight_transfer: bool = True

    def __post_init__(self) -> None:
        if any(type(value) is not bool for value in asdict(self).values()):
            raise ToolkitError("handling_switch", "Handling component switches must be booleans.")


@dataclass(frozen=True)
class ClassScale:
    vehicle_class: str
    multipliers: HandlingValues = HandlingValues()

    def __post_init__(self) -> None:
        identifier(self.vehicle_class)
        bounded_multipliers(self.multipliers)


def bounded_multipliers(values: HandlingValues) -> None:
    if not isinstance(values, HandlingValues):
        raise ToolkitError("handling_profile", "Typed handling multipliers required.")
    for name, value in asdict(values).items():
        integer(value, name, 7_500, 12_500)


@dataclass(frozen=True)
class HandlingProfile:
    name: str = "stock"
    multipliers: HandlingValues = HandlingValues()
    class_scales: tuple[ClassScale, ...] = ()

    def __post_init__(self) -> None:
        if self.name not in {"stock", "arcade", "balanced", "realistic", "custom"}:
            raise ToolkitError("handling_profile", "Choose stock, arcade, balanced, realistic or custom.")
        bounded_multipliers(self.multipliers)
        if not isinstance(self.class_scales, tuple) or len(self.class_scales) > 16 or not all(isinstance(c, ClassScale) for c in self.class_scales):
            raise ToolkitError("handling_class", "Provide at most 16 typed class scales.")
        if len({c.vehicle_class for c in self.class_scales}) != len(self.class_scales):
            raise ToolkitError("handling_class", "Vehicle class scales must be unique.")
        if self.name == "stock" and (self.multipliers != HandlingValues() or self.class_scales):
            raise ToolkitError("handling_stock", "Stock must preserve every baseline value exactly.")
        for scale in self.class_scales:
            self.effective(scale.vehicle_class)

    def effective(self, vehicle_class: str) -> HandlingValues:
        identifier(vehicle_class)
        scale = next((c.multipliers for c in self.class_scales if c.vehicle_class == vehicle_class), HandlingValues())
        result = {}
        for item in fields(HandlingValues):
            numerator = getattr(self.multipliers, item.name) * getattr(scale, item.name)
            if not 75_000_000 <= numerator <= 125_000_000:
                raise ToolkitError("handling_class_bounds", "Combined profile/class scaling must stay within 0.75–1.25.")
            result[item.name] = numerator // 10_000
        return HandlingValues(**result)

    @classmethod
    def named(cls, name: str) -> HandlingProfile:
        if name in {"stock", "original", "custom"}:
            return cls("custom" if name == "custom" else "stock")
        if name == "arcade":
            return cls(name, HandlingValues(11_500, 9_000, 11_000, 11_000, 9_500, 11_000, 8_500, 8_500))
        if name == "balanced":
            return cls(name, HandlingValues(10_500, 10_000, 10_250, 10_250, 10_000, 10_500, 9_500, 9_500))
        if name == "realistic":
            return cls(name, HandlingValues(9_000, 11_000, 9_500, 9_500, 10_500, 11_000, 11_000, 11_500))
        raise ToolkitError("handling_profile", "Unknown handling profile.")

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: object) -> HandlingProfile:
        if not isinstance(value, dict) or set(value) != {"name", "multipliers", "class_scales"} or not isinstance(value["class_scales"], list):
            raise ToolkitError("handling_schema", "Profile needs name, multipliers and class_scales.")
        try:
            scales = []
            for item in value["class_scales"]:
                if not isinstance(item, dict) or set(item) != {"vehicle_class", "multipliers"}:
                    raise ToolkitError("handling_schema", "Invalid class scale.")
                scales.append(ClassScale(item["vehicle_class"], HandlingValues(**item["multipliers"])))
            return cls(value["name"], HandlingValues(**value["multipliers"]), tuple(scales))
        except (TypeError, ValueError) as exc:
            if isinstance(exc, ToolkitError):
                raise
            raise ToolkitError("handling_schema", "Invalid handling profile values.") from exc


@dataclass(frozen=True)
class HandlingBaseline:
    identity: Identity
    world: WorldStamp
    vehicle_id: str
    vehicle_generation: int
    vehicle_class: str
    values: HandlingValues
    minimum: HandlingValues
    maximum: HandlingValues
    revision: int
    verified: bool
    available: bool = False

    def __post_init__(self) -> None:
        identifier(self.vehicle_id)
        identifier(self.vehicle_class)
        integer(self.vehicle_generation, "vehicle generation", 1)
        integer(self.revision, "handling revision")
        if not isinstance(self.identity, Identity) or not isinstance(self.world, WorldStamp) or type(self.verified) is not bool or type(self.available) is not bool:
            raise ToolkitError("handling_baseline", "Typed identity/world and explicit baseline evidence required.")
        self.validate(self.values)

    def validate(self, values: HandlingValues) -> None:
        if not all(isinstance(v, HandlingValues) for v in (values, self.minimum, self.maximum)):
            raise ToolkitError("handling_baseline", "Typed baseline ranges required.")
        for item in fields(HandlingValues):
            if not getattr(self.minimum, item.name) <= getattr(values, item.name) <= getattr(self.maximum, item.name):
                raise ToolkitError("handling_host_bounds", f"{item.name} is outside the host's verified range.")


def compose(baseline: HandlingBaseline, profile: HandlingProfile, switches: HandlingSwitches) -> HandlingValues:
    if not isinstance(baseline, HandlingBaseline) or not baseline.verified or not baseline.world.supported:
        raise ToolkitError("handling_baseline", "A supported, verified baseline is required.")
    if not baseline.available:
        raise ToolkitError("handling_ownership", "Handling settings are owned/reserved by another contribution or ownership is unknown.")
    if not isinstance(profile, HandlingProfile) or not isinstance(switches, HandlingSwitches):
        raise ToolkitError("handling_profile", "Typed handling policy required.")
    multipliers = profile.effective(baseline.vehicle_class)
    result = HandlingValues(**{f.name: (getattr(baseline.values, f.name) * getattr(multipliers, f.name) // 10_000
                                     if getattr(switches, f.name) else getattr(baseline.values, f.name)) for f in fields(HandlingValues)})
    baseline.validate(result)
    return result


@dataclass(frozen=True)
class HandlingPreview:
    operation_id: str
    context: Context
    baseline: HandlingBaseline
    proposed: HandlingValues


@dataclass(frozen=True)
class HandlingLease:
    token: str
    baseline: HandlingBaseline
    applied: HandlingValues
    revision: int
