"""Immutable, typed data exchanged with a trusted runtime adapter."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import re

from .errors import ToolkitError

MAX_UNITS = 2**63 - 1
PROTOCOL_VERSION = 2


def integer(value: object, name: str, minimum: int = 0, maximum: int = MAX_UNITS) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ToolkitError("invalid_value", f"{name} must be an integer from {minimum} to {maximum}.")
    return value


def identifier(value: str, name: str = "identifier") -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value):
        raise ToolkitError("invalid_identifier", f"Invalid {name}.")
    return value


class HostKind(str, Enum):
    SIMULATION = "simulation"
    NATIVE = "native"
    UNSUPPORTED = "unsupported"


class Mode(str, Enum):
    OFFLINE_SINGLEPLAYER = "offline_singleplayer"
    ONLINE = "online"
    UNKNOWN = "unknown"


class Capability(str, Enum):
    ATM_EXACT = "atm_exact"
    OUTFITS = "outfits_owned_restore"
    REST = "parked_time_advance"
    DECAY = "passive_decay_events"
    NEEDS = "attributed_passive_needs"
    HANDLING = "owned_vehicle_handling"


class Focus(str, Enum):
    GAME = "game"
    ATM = "atm"
    OUTFITS = "outfits"
    OTHER = "other"


class Direction(str, Enum):
    DEPOSIT = "deposit"
    WITHDRAW = "withdraw"


class Mechanic(str, Enum):
    RELATIONSHIP = "relationship"
    WORKOUT = "workout"
    HUNGER = "hunger"
    FATIGUE = "fatigue"


class DecaySource(str, Enum):
    PASSIVE = "passive"
    STORY = "story"
    OTHER = "other"


@dataclass(frozen=True)
class WorldStamp:
    world_id: str = "unknown"
    build_id: str = "unknown"
    save_schema: int = 0
    supported: bool = False

    def __post_init__(self) -> None:
        identifier(self.world_id, "world")
        identifier(self.build_id, "build")
        integer(self.save_schema, "save schema", 0, 1_000_000)
        if type(self.supported) is not bool or (self.supported and self.save_schema == 0):
            raise ToolkitError("world", "Supported worlds need a known positive save schema.")


@dataclass(frozen=True)
class Manifest:
    adapter_id: str
    kind: HostKind
    capabilities: frozenset[Capability]
    protocol_version: int = PROTOCOL_VERSION
    target_build: str = ""
    api_reference: str = ""
    worlds: frozenset[WorldStamp] = frozenset()


@dataclass(frozen=True)
class Identity:
    session: str
    profile: str
    character: str
    generation: int

    def __post_init__(self) -> None:
        for value in (self.session, self.profile, self.character):
            identifier(value)
        integer(self.generation, "generation")


@dataclass(frozen=True)
class VehicleState:
    vehicle_id: str
    parked: bool
    speed_mm_per_second: int
    stationary_ms: int
    safe_seat: bool
    protected: bool = False
    generation: int = 1
    vehicle_class: str = "unknown"
    supported: bool = False


@dataclass(frozen=True)
class Context:
    identity: Identity
    revision: int
    scene_epoch: int
    time_epoch: int
    game_minutes: int
    mode: Mode
    focus: Focus
    mission: bool = False
    cutscene: bool = False
    threatened: bool = False
    pursuit: bool = False
    alive: bool = True
    paused: bool = False
    vehicle: VehicleState | None = None
    world: WorldStamp = field(default_factory=WorldStamp)


@dataclass(frozen=True)
class MoneyRules:
    decimals: int = 2
    minimum: int = 1
    maximum: int = 1_000_000
    increment: int = 1

    def __post_init__(self) -> None:
        integer(self.decimals, "decimals", 0, 4)
        integer(self.minimum, "minimum", 1)
        integer(self.maximum, "maximum", self.minimum)
        integer(self.increment, "increment", 1, self.maximum)

    def validate(self, units: int) -> None:
        integer(units, "amount", self.minimum, self.maximum)
        if units % self.increment:
            raise ToolkitError("amount_increment", "Amount is not a permitted transaction increment.")


@dataclass(frozen=True)
class Account:
    cash: int
    bank: int
    revision: int
    rules: MoneyRules
    capacity: int = MAX_UNITS

    def __post_init__(self) -> None:
        integer(self.capacity, "capacity", 1)
        integer(self.cash, "cash", 0, self.capacity)
        integer(self.bank, "bank", 0, self.capacity)
        integer(self.revision, "account revision")


@dataclass(frozen=True)
class TransactionRequest:
    operation_id: str
    context: Context
    account_revision: int
    direction: Direction
    units: int


@dataclass(frozen=True)
class TransactionReceipt:
    operation_id: str
    units: int
    direction: Direction
    cash: int
    bank: int


@dataclass(frozen=True)
class Piece:
    slot: str
    item: str

    def __post_init__(self) -> None:
        identifier(self.slot, "slot")
        identifier(self.item, "item")


@dataclass(frozen=True)
class Outfit:
    model: str
    pieces: tuple[Piece, ...]

    def __post_init__(self) -> None:
        identifier(self.model, "character model")
        if not isinstance(self.pieces, tuple) or not 1 <= len(self.pieces) <= 16:
            raise ToolkitError("invalid_outfit", "An outfit needs 1 to 16 explicit slots.")
        if not all(isinstance(p, Piece) for p in self.pieces):
            raise ToolkitError("invalid_outfit", "Outfit pieces must be typed pieces.")
        if len({p.slot for p in self.pieces}) != len(self.pieces):
            raise ToolkitError("duplicate_slot", "Outfit slots must be unique.")


@dataclass(frozen=True)
class Preset:
    name: str
    outfit: Outfit

    def __post_init__(self) -> None:
        if (not isinstance(self.name, str) or not 1 <= len(self.name) <= 64
                or self.name != self.name.strip() or any(not c.isprintable() or c in "/\\" for c in self.name)):
            raise ToolkitError("invalid_name", "Preset name must be 1 to 64 printable characters without slashes.")
        if not isinstance(self.outfit, Outfit):
            raise ToolkitError("invalid_outfit", "Preset needs a typed outfit.")


@dataclass(frozen=True)
class SlotOptions:
    slot: str
    unlocked_items: frozenset[str]


@dataclass(frozen=True)
class Wardrobe:
    model: str
    slots: tuple[SlotOptions, ...]

    def validate(self, outfit: Outfit) -> None:
        if outfit.model != self.model:
            raise ToolkitError("character_mismatch", "Preset belongs to another character model.")
        options = {s.slot: s.unlocked_items for s in self.slots}
        if len(options) != len(self.slots) or set(options) != {p.slot for p in outfit.pieces}:
            raise ToolkitError("invalid_slots", "Preset must specify every supported slot exactly once.")
        if any(p.item not in options[p.slot] for p in outfit.pieces):
            raise ToolkitError("locked_item", "Preset contains an unknown or locked item.")


@dataclass(frozen=True)
class OutfitPreview:
    operation_id: str
    context: Context
    preset: Preset
    previous: Outfit


@dataclass(frozen=True)
class OutfitLease:
    token: str
    identity: Identity
    original: Outfit
    applied: Outfit
    appearance_revision: int
    world: WorldStamp = field(default_factory=WorldStamp)


@dataclass(frozen=True)
class OutfitSnapshot:
    name: str
    identity: Identity
    world: WorldStamp
    outfit: Outfit
    context_revision: int
    schema_version: int = 1

    def __post_init__(self) -> None:
        Preset(self.name, self.outfit)
        integer(self.context_revision, "snapshot revision")
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ToolkitError("snapshot_version", "Only outfit snapshot schema 1 is supported.")
        if not isinstance(self.identity, Identity) or not isinstance(self.world, WorldStamp) or not self.world.supported:
            raise ToolkitError("snapshot_world", "Snapshots need a supported world and typed identity.")


@dataclass(frozen=True)
class OutfitChange:
    slot: str
    before: str
    after: str


class RestoreStatus(str, Enum):
    RESTORED = "restored"
    DEFERRED = "deferred_unsafe"
    SUPERSEDED = "superseded"
    IDENTITY_CHANGED = "identity_changed"
    ORIGINAL_INVALID = "original_invalid"
    CLOSED = "already_closed"


@dataclass(frozen=True)
class RestoreResult:
    token: str
    status: RestoreStatus


@dataclass(frozen=True)
class RestRequest:
    operation_id: str
    context: Context
    minutes: int


@dataclass(frozen=True)
class TimeJump:
    operation_id: str
    identity: Identity
    before_minutes: int
    after_minutes: int
    time_epoch: int


@dataclass(frozen=True)
class RestResult:
    jump: TimeJump
    observer_errors: tuple[str, ...]


@dataclass(frozen=True)
class DecayEvent:
    event_id: str
    identity: Identity
    time_epoch: int
    sequence: int
    elapsed_game_seconds: int
    mechanic: Mechanic
    channel: str
    baseline_units: int
    source: DecaySource
    world: WorldStamp = field(default_factory=WorldStamp)

    def __post_init__(self) -> None:
        identifier(self.event_id, "event id")
        identifier(self.channel, "decay channel")
        integer(self.time_epoch, "time epoch")
        integer(self.sequence, "sequence", 1)
        integer(self.elapsed_game_seconds, "elapsed game seconds", 0, 86_400)
        integer(self.baseline_units, "baseline decay units", 0, 1_000_000_000)
        if not isinstance(self.mechanic, Mechanic) or not isinstance(self.source, DecaySource):
            raise ToolkitError("invalid_event", "Unknown decay mechanic/source.")


@dataclass(frozen=True)
class DecayDecision:
    event_id: str
    units: int
    multiplier_bps: int
    reason: str
    time_scale_bps: int = 10_000
