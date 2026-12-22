"""Deterministic synthetic scenario driven through the public toolkit API."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .config import FeatureToggles, ToolkitConfig
from .config_editor import ConfigWorkspace
from .core import Toolkit
from .errors import OutcomeUnknown, ToolkitError
from .handling_models import HandlingProfile
from .intents import IntentJournal
from .input import InputRouter
from .models import DecayEvent, DecaySource, Direction, Focus, Mechanic, Outfit, Piece, Preset, VehicleState
from .simulation import SimulationRuntime
from .storage import PresetStore
from .unsupported import UnsupportedRuntime
from .snapshots import parse_snapshot, snapshot_dict


def run_demo(config: ToolkitConfig | None = None) -> dict[str, object]:
    host = SimulationRuntime()
    demo_config = config if config is not None else ToolkitConfig(
        FeatureToggles(True, True, True, True, True, True, True, True), 5_000, 15_000,
        hunger_bps=7_500, fatigue_bps=5_000, handling_profile=HandlingProfile.named("balanced"))
    toolkit = Toolkit(host, demo_config, instance_id="deterministic-demo")
    host.set_context(focus=Focus.ATM)
    before = host.account()
    quote = toolkit.atm.quote("12.34", Direction.DEPOSIT)
    receipt = toolkit.atm.submit(quote.operation_id)
    duplicate = toolkit.atm.submit(quote.operation_id)
    cancelled = toolkit.atm.quote("2.00", Direction.WITHDRAW)
    toolkit.atm.cancel(cancelled.operation_id)
    host.set_context(focus=Focus.OUTFITS)
    original = toolkit.outfits.capture("Synthetic original")
    snapshot = toolkit.outfits.snapshot("Synthetic original")
    alternate = Preset("Synthetic evening", Outfit("synthetic-model", (
        Piece("top", "synthetic-jacket"), Piece("legs", "synthetic-shorts"),
    )))
    with TemporaryDirectory(prefix="leonida-qol-demo-") as temporary:
        with PresetStore(Path(temporary)) as store:
            store.put(original)
            store.put(alternate)
        with PresetStore(Path(temporary)) as reopened:
            persisted = reopened.get(alternate.name)
            preset_count = len(reopened.list())
    preview = toolkit.outfits.preview(persisted)
    changes = toolkit.outfits.changes(preview)
    lease = toolkit.outfits.apply(preview.operation_id)
    restoration = toolkit.outfits.restore(lease.token)
    host.set_context(focus=Focus.GAME, vehicle=VehicleState("synthetic-car", True, 0, 5_000, True,
                                                         vehicle_class="synthetic-sedan", supported=True))
    handling = {"enabled": demo_config.features.handling, "native_verified": False}
    if demo_config.features.handling:
        handling_before = host.current_handling
        handling_preview = toolkit.handling.preview()
        toolkit.handling.apply(handling_preview.operation_id)
        handling["changed"] = host.current_handling != handling_before
        handling["restoration"] = toolkit.handling.restore().status.value
        handling["baseline_restored"] = host.current_handling == handling_before
    observed: list[str] = []
    toolkit.rest.subscribe("demo-observer", lambda jump: observed.append(jump.operation_id))
    rest = toolkit.rest.rest(60)
    context = host.snapshot()
    relationship = DecayEvent("synthetic-relationship-1", context.identity, context.time_epoch, 1, 60,
                              Mechanic.RELATIONSHIP, "synthetic-friend", 8, DecaySource.PASSIVE, world=context.world)
    workout = DecayEvent("synthetic-workout-1", context.identity, context.time_epoch, 1, 60,
                         Mechanic.WORKOUT, "synthetic-fitness", 10, DecaySource.PASSIVE, world=context.world)
    rel_result = host.deliver_decay(relationship, toolkit.decay.evaluate, other_loss=3)
    workout_result = host.deliver_decay(workout, toolkit.decay.evaluate)
    host.set_context(mission=True)
    story = DecayEvent("synthetic-story-1", context.identity, context.time_epoch, 2, 60,
                       Mechanic.RELATIONSHIP, "synthetic-friend", 7, DecaySource.STORY, world=context.world)
    story_result = host.deliver_decay(story, toolkit.decay.evaluate)
    refused = ""
    try:
        toolkit.rest.rest(60)
    except ToolkitError as exc:
        refused = exc.code
    host.set_context(mission=False)
    needs = {}
    for mechanic in (Mechanic.HUNGER, Mechanic.FATIGUE):
        event = DecayEvent(f"synthetic-{mechanic.value}", context.identity, context.time_epoch, 1, 60,
                           mechanic, f"synthetic-{mechanic.value}", 8, DecaySource.PASSIVE, context.world)
        needs[mechanic.value] = host.deliver_decay(event, toolkit.decay.evaluate).units
    router = InputRouter({"confirm": "synthetic-button"})
    press = router.observe("synthetic-button", True, focused=True)
    repeated_press = router.observe("synthetic-button", True, focused=True)
    cleanup = toolkit.close()
    return {
        "evidence": "synthetic_only",
        "native_verified": False,
        "configuration": demo_config.to_dict(),
        "atm": {"requested_minor_units": quote.units, "before_cash": before.cash, "before_bank": before.bank,
                "receipt": asdict(receipt), "repeat_returns_same_receipt": receipt == duplicate,
                "host_submissions": host.transact_calls, "cancelled_quote": cancelled.operation_id},
        "outfits": {"persisted_presets_after_restart": preset_count, "restoration": restoration.status.value,
                    "original_restored": host.current_outfit == original.outfit, "changed_slots": len(changes),
                    "snapshot_roundtrip": parse_snapshot(snapshot_dict(snapshot)) == snapshot},
        "handling": handling,
        "needs": {"baseline_units_each": 8, **needs, "timers_created": 0},
        "rest": {"before_minutes": rest.jump.before_minutes, "after_minutes": rest.jump.after_minutes,
                 "notifications": len(observed), "host_advances": host.advance_calls},
        "decay": {"relationship_units": rel_result.units, "workout_units": workout_result.units,
                  "story_units": story_result.units, "other_contribution_units": host.decay_totals["other"]},
        "mission_rest_refusal": refused,
        "input": {"fresh_press": press is not None, "held_press_suppressed": repeated_press is None},
        "cleanup_results": [asdict(result) for result in cleanup],
        "durable_intents": _journal_demo(),
        "configuration_editing": _configuration_demo(),
        "unsupported_host": Toolkit(UnsupportedRuntime()).status(),
    }


def _configuration_demo() -> dict[str, object]:
    original = ConfigWorkspace("free_roam", "arcade")
    customized = original.set("features.handling", True).set("handling_profile.multipliers.grip", 10_750)
    restored = customized.reset("handling")
    return {"selected_preset": customized.selected_preset, "divergence": customized.to_dict()["divergence"],
            "reset_restores_starting_point": restored.effective() == original.effective(),
            "unrelated_atm_enabled": customized.effective().features.atm}


def _journal_demo() -> dict[str, object]:
    config = ToolkitConfig(FeatureToggles(atm=True))
    with TemporaryDirectory(prefix="leonida-qol-intent-demo-") as temporary:
        directory = Path(temporary)
        host = SimulationRuntime()
        host.set_context(focus=Focus.ATM)
        with IntentJournal(directory / "successful") as journal:
            toolkit = Toolkit(host, config, intent_journal=journal, instance_id="journal-demo")
            quote = toolkit.atm.quote("1.23", Direction.DEPOSIT)
            receipt = toolkit.atm.submit(quote.operation_id)
            toolkit.close()
        with IntentJournal(directory / "successful") as journal:
            reopened = Toolkit(host, config, intent_journal=journal, instance_id="journal-reopened")
            replayed = reopened.atm.submit(quote.operation_id)
            duplicate_safe = replayed == receipt and host.transact_calls == 1
        host = SimulationRuntime()
        host.set_context(focus=Focus.ATM)
        with IntentJournal(directory / "uncertain") as journal:
            toolkit = Toolkit(host, config, intent_journal=journal, instance_id="uncertain-demo")
            quote = toolkit.atm.quote("1.00", Direction.DEPOSIT)
            host.fail_after_transaction = True
            try:
                toolkit.atm.submit(quote.operation_id)
            except OutcomeUnknown:
                pass
        with IntentJournal(directory / "uncertain") as journal:
            reopened = Toolkit(host, config, intent_journal=journal, instance_id="uncertain-reopened")
            blocked = reopened.atm.needs_reconciliation
        return {"receipt_survives_restart_without_resubmission": duplicate_safe,
                "unknown_outcome_blocks_after_restart": blocked, "unknown_host_submissions": host.transact_calls}
