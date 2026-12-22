"""Deterministic synthetic scenario driven through the public toolkit API."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .config import FeatureToggles, ToolkitConfig
from .core import Toolkit
from .errors import ToolkitError
from .input import InputRouter
from .models import DecayEvent, DecaySource, Direction, Focus, Mechanic, Outfit, Piece, Preset, VehicleState
from .simulation import SimulationRuntime
from .storage import PresetStore
from .unsupported import UnsupportedRuntime


def run_demo(config: ToolkitConfig | None = None) -> dict[str, object]:
    host = SimulationRuntime()
    demo_config = config if config is not None else ToolkitConfig(FeatureToggles(True, True, True, True, True), 5_000, 15_000)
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
    lease = toolkit.outfits.apply(preview.operation_id)
    restoration = toolkit.outfits.restore(lease.token)
    host.set_context(focus=Focus.GAME, vehicle=VehicleState("synthetic-car", True, 0, 5_000, True))
    observed: list[str] = []
    toolkit.rest.subscribe("demo-observer", lambda jump: observed.append(jump.operation_id))
    rest = toolkit.rest.rest(60)
    context = host.snapshot()
    relationship = DecayEvent("synthetic-relationship-1", context.identity, context.time_epoch, 1, 60,
                              Mechanic.RELATIONSHIP, "synthetic-friend", 8, DecaySource.PASSIVE)
    workout = DecayEvent("synthetic-workout-1", context.identity, context.time_epoch, 1, 60,
                         Mechanic.WORKOUT, "synthetic-fitness", 10, DecaySource.PASSIVE)
    rel_result = host.deliver_decay(relationship, toolkit.decay.evaluate, other_loss=3)
    workout_result = host.deliver_decay(workout, toolkit.decay.evaluate)
    host.set_context(mission=True)
    story = DecayEvent("synthetic-story-1", context.identity, context.time_epoch, 2, 60,
                       Mechanic.RELATIONSHIP, "synthetic-friend", 7, DecaySource.STORY)
    story_result = host.deliver_decay(story, toolkit.decay.evaluate)
    refused = ""
    try:
        toolkit.rest.rest(60)
    except ToolkitError as exc:
        refused = exc.code
    host.set_context(mission=False)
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
                    "original_restored": host.current_outfit == original.outfit},
        "rest": {"before_minutes": rest.jump.before_minutes, "after_minutes": rest.jump.after_minutes,
                 "notifications": len(observed), "host_advances": host.advance_calls},
        "decay": {"relationship_units": rel_result.units, "workout_units": workout_result.units,
                  "story_units": story_result.units, "other_contribution_units": host.decay_totals["other"]},
        "mission_rest_refusal": refused,
        "input": {"fresh_press": press is not None, "held_press_suppressed": repeated_press is None},
        "cleanup_results": [asdict(result) for result in cleanup],
        "unsupported_host": Toolkit(UnsupportedRuntime()).status(),
    }
