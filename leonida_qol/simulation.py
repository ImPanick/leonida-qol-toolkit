"""Synthetic, in-memory reference host. These IDs have no game meaning.

This is a contract demonstrator and test fixture, never a GTA adapter.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from threading import RLock

from .atm import check_funds
from .errors import OutcomeUnknown, ToolkitError
from .handling_models import HandlingBaseline, HandlingLease, HandlingPreview, HandlingValues
from .models import (
    Account, Capability, Context, DecayDecision, DecayEvent, DecaySource, Direction,
    Focus, HostKind, Identity, Manifest, Mechanic, Mode, MoneyRules, Outfit, OutfitLease,
    OutfitPreview, Piece, RestRequest, RestoreResult, RestoreStatus, SlotOptions,
    TimeJump, TransactionReceipt, TransactionRequest, Wardrobe, WorldStamp, integer,
)
from .safety import require_capability, require_expected, require_parked, require_safe, require_world

SYNTHETIC_WORLD = WorldStamp("synthetic-world", "synthetic-build-v1", 1, True)

SYNTHETIC_WARDROBE = Wardrobe("synthetic-model", (
    SlotOptions("top", frozenset({"synthetic-shirt", "synthetic-jacket"})),
    SlotOptions("legs", frozenset({"synthetic-trousers", "synthetic-shorts"})),
))
SYNTHETIC_OUTFIT = Outfit("synthetic-model", (
    Piece("top", "synthetic-shirt"), Piece("legs", "synthetic-trousers"),
))


class SimulationRuntime:
    MAX_LEDGER = 2_048

    def __init__(self, *, capabilities: frozenset[Capability] | None = None) -> None:
        self._lock = RLock()
        self._manifest = Manifest("synthetic-reference-v1", HostKind.SIMULATION,
                                  frozenset(Capability) if capabilities is None else capabilities, worlds=frozenset({SYNTHETIC_WORLD}))
        self._context = Context(Identity("synthetic-session", "synthetic-profile", "synthetic-character", 1),
                                0, 0, 0, 480, Mode.OFFLINE_SINGLEPLAYER, Focus.GAME, world=SYNTHETIC_WORLD)
        self._account = Account(100_000, 200_000, 0, MoneyRules())
        self._wardrobe = SYNTHETIC_WARDROBE
        self._outfit = SYNTHETIC_OUTFIT
        self._appearance_revision = 0
        self._transactions: dict[str, tuple[TransactionRequest, TransactionReceipt]] = {}
        self._applications: dict[str, tuple[OutfitPreview, OutfitLease]] = {}
        self._leases: dict[str, OutfitLease] = {}
        self._jumps: dict[str, tuple[RestRequest, TimeJump]] = {}
        self._decay_events: dict[str, tuple[DecayEvent, int, DecayDecision]] = {}
        self.decay_totals: dict[str, int] = {"passive": 0, "story": 0, "other": 0}
        self.transact_calls = 0
        self.apply_calls = 0
        self.advance_calls = 0
        self.fail_after_transaction = False
        self.fail_after_time_advance = False
        self.handling_read_calls = 0
        self.handling_apply_calls = 0
        self._handling_states: dict[tuple[object, ...], tuple[HandlingValues, int]] = {}
        self._handling_lease: HandlingLease | None = None
        self._handling_applications: dict[str, tuple[HandlingPreview, HandlingLease]] = {}
        self._handling_external_claims: set[tuple[object, ...]] = set()
        self.handling_verified = True

    def read_handling(self, expected: Context) -> HandlingBaseline:
        with self._lock:
            self.handling_read_calls += 1
            require_capability(self.manifest, Capability.HANDLING)
            require_expected(self._context, expected, Focus.GAME, self.manifest)
            require_parked(self._context)
            vehicle = self._context.vehicle
            if vehicle is None or vehicle.supported is not True or vehicle.vehicle_class not in {"synthetic-sedan", "synthetic-sport", "synthetic-heavy"}:
                raise ToolkitError("handling_vehicle", "No supported synthetic handling baseline exists for this vehicle.")
            values, revision = self._handling_states.get(self._handling_key(), (HandlingValues(), 0))
            return HandlingBaseline(self._context.identity, self._context.world, vehicle.vehicle_id, vehicle.generation,
                                    vehicle.vehicle_class, values, HandlingValues(**{k: 1_000 for k in values.__dataclass_fields__}),
                                    HandlingValues(**{k: 20_000 for k in values.__dataclass_fields__}), revision, self.handling_verified,
                                    self._handling_key() not in self._handling_external_claims and self._handling_lease is None)

    def _handling_key(self) -> tuple[object, ...]:
        vehicle = self._context.vehicle
        if vehicle is None:
            raise ToolkitError("handling_vehicle", "No vehicle is selected.")
        return self._context.identity, self._context.world, vehicle.vehicle_id, vehicle.generation

    def _set_handling(self, values: HandlingValues) -> int:
        key = self._handling_key()
        if key not in self._handling_states and len(self._handling_states) >= 256:
            raise ToolkitError("handling_limit", "Synthetic vehicle settings bound reached.")
        revision = self._handling_states.get(key, (HandlingValues(), 0))[1] + 1
        self._handling_states[key] = (values, revision)
        return revision

    @property
    def current_handling(self) -> HandlingValues:
        with self._lock:
            return self._handling_states.get(self._handling_key(), (HandlingValues(), 0))[0]

    def external_handling_change(self, values: HandlingValues) -> None:
        with self._lock:
            if not isinstance(values, HandlingValues):
                raise ToolkitError("handling_values", "Typed handling values required.")
            self._set_handling(values)
            self._handling_external_claims.add(self._handling_key())
            self._bump()

    def apply_handling(self, preview: HandlingPreview) -> HandlingLease:
        with self._lock:
            self.handling_apply_calls += 1
            require_capability(self.manifest, Capability.HANDLING)
            previous = self._handling_applications.get(preview.operation_id)
            if previous is not None:
                if previous[0] != preview:
                    raise ToolkitError("operation_collision", "Handling operation ID was reused with other contents.")
                return previous[1]
            if len(self._handling_applications) >= self.MAX_LEDGER:
                raise ToolkitError("handling_limit", "Synthetic handling ledger bound reached.")
            baseline = self.read_handling(preview.context)
            if self._handling_lease is not None or baseline != preview.baseline or not baseline.verified or not baseline.available:
                raise ToolkitError("handling_conflict", "Handling baseline changed or another contribution owns the session settings.")
            baseline.validate(preview.proposed)
            # Even a direct host caller cannot exceed the relative composition bound.
            for name in baseline.values.__dataclass_fields__:
                before, after = getattr(baseline.values, name), getattr(preview.proposed, name)
                if not before * 7_500 // 10_000 <= after <= before * 12_500 // 10_000:
                    raise ToolkitError("handling_bounds", "Handling proposal exceeds allowed relative bounds.")
            revision = self._set_handling(preview.proposed)
            self._handling_lease = HandlingLease(f"handling:{preview.operation_id}", baseline, preview.proposed, revision)
            self._handling_applications[preview.operation_id] = (preview, self._handling_lease)
            self._bump()
            return self._handling_lease

    def restore_handling(self, lease: HandlingLease) -> RestoreResult:
        with self._lock:
            require_capability(self.manifest, Capability.HANDLING)
            if self._handling_lease is None:
                return RestoreResult(lease.token, RestoreStatus.CLOSED)
            if self._handling_lease != lease:
                raise ToolkitError("handling_lease", "Handling lease does not match this host's ownership.")
            vehicle = self._context.vehicle
            baseline = lease.baseline
            status = RestoreStatus.RESTORED
            owned_key = baseline.identity, baseline.world, baseline.vehicle_id, baseline.vehicle_generation
            values, revision = self._handling_states.get(owned_key, (HandlingValues(), 0))
            if self._context.identity != baseline.identity or self._context.world != baseline.world:
                status = RestoreStatus.IDENTITY_CHANGED
            elif vehicle is None or vehicle.vehicle_id != baseline.vehicle_id:
                return RestoreResult(lease.token, RestoreStatus.DEFERRED)
            elif (vehicle.generation, vehicle.vehicle_class) != (baseline.vehicle_generation, baseline.vehicle_class):
                status = RestoreStatus.IDENTITY_CHANGED
            elif revision != lease.revision or values != lease.applied:
                status = RestoreStatus.SUPERSEDED
            else:
                try:
                    require_parked(self._context)
                    require_world(self.manifest, self._context)
                except ToolkitError:
                    return RestoreResult(lease.token, RestoreStatus.DEFERRED)
                self._set_handling(baseline.values)
                self._bump()
            if status is RestoreStatus.IDENTITY_CHANGED and (values, revision) == (lease.applied, lease.revision):
                self._handling_states.pop(owned_key, None)  # Retire only this synthetic session's owned state.
            self._handling_lease = None
            return RestoreResult(lease.token, status)

    @property
    def manifest(self) -> Manifest:
        return self._manifest

    def snapshot(self) -> Context:
        with self._lock:
            return self._context

    def set_context(self, **changes: object) -> None:
        """Synthetic test control; every external context change invalidates previews."""
        with self._lock:
            if "revision" in changes:
                raise ToolkitError("revision", "Context revisions are owned by the synthetic host.")
            self._context = replace(self._context, **changes, revision=self._context.revision + 1)

    def _bump(self, **changes: object) -> None:
        self._context = replace(self._context, **changes, revision=self._context.revision + 1)

    def account(self) -> Account:
        with self._lock:
            require_capability(self.manifest, Capability.ATM_EXACT)
            return self._account

    def set_account(self, account: Account) -> None:
        with self._lock:
            self._account = replace(account, revision=self._account.revision + 1)
            self._bump()

    def transact(self, request: TransactionRequest) -> TransactionReceipt:
        with self._lock:
            self.transact_calls += 1
            require_capability(self.manifest, Capability.ATM_EXACT)
            previous = self._transactions.get(request.operation_id)
            if previous is not None:
                if previous[0] != request:
                    raise ToolkitError("operation_collision", "Operation ID was reused with another transaction.")
                return previous[1]
            if len(self._transactions) >= self.MAX_LEDGER:
                raise ToolkitError("ledger_limit", "Synthetic ledger capacity reached.")
            require_expected(self._context, request.context, Focus.ATM, self.manifest)
            if request.account_revision != self._account.revision:
                raise ToolkitError("stale_account", "Balances changed after the quote.")
            check_funds(self._account, request.direction, request.units)
            sign = -1 if request.direction is Direction.DEPOSIT else 1
            self._account = replace(self._account, cash=self._account.cash + sign * request.units,
                                    bank=self._account.bank - sign * request.units, revision=self._account.revision + 1)
            receipt = TransactionReceipt(request.operation_id, request.units, request.direction, self._account.cash, self._account.bank)
            self._transactions[request.operation_id] = (request, receipt)
            self._bump()
            if self.fail_after_transaction:
                raise OutcomeUnknown("Synthetic response lost after commit.")
            return receipt

    def wardrobe(self, expected: Context) -> Wardrobe:
        with self._lock:
            require_capability(self.manifest, Capability.OUTFITS)
            require_expected(self._context, expected, Focus.OUTFITS, self.manifest)
            return self._wardrobe

    def capture_outfit(self, expected: Context) -> Outfit:
        with self._lock:
            require_capability(self.manifest, Capability.OUTFITS)
            require_expected(self._context, expected, Focus.OUTFITS, self.manifest)
            return self._outfit

    @property
    def current_outfit(self) -> Outfit:
        with self._lock:
            return self._outfit

    def external_outfit_change(self, outfit: Outfit) -> None:
        """Simulate another mod, a scene or the user replacing the appearance."""
        with self._lock:
            self._wardrobe.validate(outfit)
            self._outfit = outfit
            self._appearance_revision += 1
            self._bump()

    def set_wardrobe(self, wardrobe: Wardrobe) -> None:
        with self._lock:
            self._wardrobe = wardrobe
            self._bump()

    def apply_outfit(self, preview: OutfitPreview) -> OutfitLease:
        with self._lock:
            self.apply_calls += 1
            require_capability(self.manifest, Capability.OUTFITS)
            previous = self._applications.get(preview.operation_id)
            if previous is not None:
                if previous[0] != preview:
                    raise ToolkitError("operation_collision", "Operation ID was reused with another outfit.")
                return previous[1]
            if len(self._applications) >= self.MAX_LEDGER or self._leases:
                raise ToolkitError("outfit_busy", "Synthetic host already has an owned appearance or a full ledger.")
            require_expected(self._context, preview.context, Focus.OUTFITS, self.manifest)
            self._wardrobe.validate(preview.preset.outfit)
            if self._outfit != preview.previous:
                raise ToolkitError("appearance_changed", "Appearance changed after preview.")
            self._appearance_revision += 1
            lease = OutfitLease(f"lease:{preview.operation_id}", self._context.identity, self._outfit,
                                preview.preset.outfit, self._appearance_revision, self._context.world)
            self._outfit = preview.preset.outfit
            self._applications[preview.operation_id] = (preview, lease)
            self._leases[lease.token] = lease
            self._bump()
            return lease

    def restore_outfit(self, lease: OutfitLease) -> RestoreResult:
        with self._lock:
            require_capability(self.manifest, Capability.OUTFITS)
            owned = self._leases.get(lease.token)
            if owned is None:
                return RestoreResult(lease.token, RestoreStatus.CLOSED)
            if owned != lease:
                raise ToolkitError("outfit_lease", "Appearance lease does not match the host's record.")
            status = RestoreStatus.RESTORED
            if self._context.identity != lease.identity or self._context.world != lease.world:
                status = RestoreStatus.IDENTITY_CHANGED
            elif self._appearance_revision != lease.appearance_revision or self._outfit != lease.applied:
                status = RestoreStatus.SUPERSEDED
            else:
                try:
                    require_safe(self._context)
                    require_world(self.manifest, self._context)
                except ToolkitError:
                    return RestoreResult(lease.token, RestoreStatus.DEFERRED)
                try:
                    self._wardrobe.validate(lease.original)
                except ToolkitError:
                    status = RestoreStatus.ORIGINAL_INVALID
                if status is RestoreStatus.RESTORED:
                    self._outfit = lease.original
                    self._appearance_revision += 1
                    self._bump()
            del self._leases[lease.token]
            return RestoreResult(lease.token, status)

    def release_outfit(self, lease: OutfitLease) -> None:
        with self._lock:
            if self._leases.get(lease.token) != lease:
                raise ToolkitError("outfit_lease", "No matching appearance lease is owned.")
            del self._leases[lease.token]

    def advance_time(self, request: RestRequest) -> TimeJump:
        with self._lock:
            self.advance_calls += 1
            require_capability(self.manifest, Capability.REST)
            previous = self._jumps.get(request.operation_id)
            if previous is not None:
                if previous[0] != request:
                    raise ToolkitError("operation_collision", "Operation ID was reused with another time advance.")
                return previous[1]
            if len(self._jumps) >= self.MAX_LEDGER:
                raise ToolkitError("ledger_limit", "Synthetic ledger capacity reached.")
            require_expected(self._context, request.context, Focus.GAME, self.manifest)
            require_parked(self._context)
            integer(request.minutes, "rest minutes", 15, 480)
            if request.minutes % 15:
                raise ToolkitError("rest_increment", "Rest uses 15-minute increments.")
            after = integer(self._context.game_minutes + request.minutes, "resulting game time")
            jump = TimeJump(request.operation_id, self._context.identity, self._context.game_minutes,
                            after, self._context.time_epoch + 1)
            self._bump(game_minutes=after, time_epoch=jump.time_epoch)
            self._jumps[request.operation_id] = (request, jump)
            if self.fail_after_time_advance:
                raise OutcomeUnknown("Synthetic response lost after time advance.")
            return jump

    def deliver_decay(self, event: DecayEvent, policy: Callable[[DecayEvent], DecayDecision], *, other_loss: int = 0) -> DecayDecision:
        """Synthetic event driver. Host consumes IDs once; other loss stays separate."""
        integer(other_loss, "other loss", 0, 1_000_000_000)
        with self._lock:
            require_capability(self.manifest, Capability.NEEDS if event.mechanic in {Mechanic.HUNGER, Mechanic.FATIGUE} else Capability.DECAY)
            previous = self._decay_events.get(event.event_id)
            if previous is not None:
                if previous[:2] != (event, other_loss):
                    raise ToolkitError("event_collision", "Decay event ID was reused.")
                return previous[2]
            if len(self._decay_events) >= self.MAX_LEDGER:
                raise ToolkitError("ledger_limit", "Synthetic event ledger capacity reached.")
            expected = self._context
            if (event.identity, event.time_epoch, event.world) != (expected.identity, expected.time_epoch, expected.world):
                raise ToolkitError("stale_event", "Synthetic event belongs to a different identity/time epoch.")
        # Never hold the host lock while invoking a client callback.
        try:
            decision = policy(event)
            if decision.event_id != event.event_id:
                raise ToolkitError("event_receipt", "Uncorrelated decay decision.")
            integer(decision.units, "decay units", 0, event.baseline_units * 2)
        except Exception:
            decision = DecayDecision(event.event_id, event.baseline_units, 10_000, "policy_error_passthrough")
        if event.source is not DecaySource.PASSIVE:
            decision = DecayDecision(event.event_id, event.baseline_units, 10_000, "source_passthrough")
        with self._lock:
            previous = self._decay_events.get(event.event_id)
            if previous is not None:
                if previous[:2] != (event, other_loss):
                    raise ToolkitError("event_collision", "Decay event ID was reused.")
                return previous[2]
            if self._context != expected:
                raise ToolkitError("stale_event", "Context changed while processing a synthetic event.")
            self._decay_events[event.event_id] = (event, other_loss, decision)
            self.decay_totals[event.source.value] += decision.units
            self.decay_totals["other"] += other_loss
            return decision
