from __future__ import annotations

from dataclasses import asdict, replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from leonida_qol import FeatureToggles, Toolkit, ToolkitConfig, ToolkitError
from leonida_qol.events import ContributionDelta, EventBus
from leonida_qol.models import Capability, DecayEvent, DecaySource, Direction, Focus, Mechanic, RestoreStatus, WorldStamp
from leonida_qol.simulation import SYNTHETIC_WORLD, SimulationRuntime
from leonida_qol.snapshots import parse_snapshot, snapshot_dict
from leonida_qol.storage import PresetStore
from tests.support import ALTERNATE, PARKED, Case, enabled


class WorldAndSnapshotTests(Case):
    def test_unknown_world_or_schema_and_build_mismatch_fail_closed(self):
        for world in (WorldStamp(), replace(SYNTHETIC_WORLD, save_schema=2), replace(SYNTHETIC_WORLD, build_id="unverified")):
            host, core = enabled()
            host.set_context(world=world, focus=Focus.ATM)
            with self.assertRaises(ToolkitError):
                core.atm.quote("1.00", Direction.DEPOSIT)
            self.assertEqual(host.transact_calls, 0)

    def test_world_change_after_quote_is_rechecked_atomically(self):
        host, core = enabled()
        host.set_context(focus=Focus.ATM)
        quote = core.atm.quote("1.00", Direction.DEPOSIT)
        host.set_context(world=replace(SYNTHETIC_WORLD, save_schema=2))
        self.assert_code("world_mismatch", host.transact, quote)
        self.assertEqual(host.account().cash, 100_000)

    def test_snapshot_roundtrip_diff_and_identity_guard(self):
        host, core = enabled()
        host.set_context(focus=Focus.OUTFITS)
        snapshot = core.outfits.snapshot("Original")
        self.assertEqual(parse_snapshot(json.loads(json.dumps(snapshot_dict(snapshot)))), snapshot)
        alternate = core.outfits.preview(ALTERNATE)
        self.assertEqual(len(core.outfits.changes(alternate)), 2)
        core.outfits.apply(alternate.operation_id)
        core.outfits.restore_all()
        self.assertEqual(core.outfits.preview_snapshot(snapshot).preset.outfit, snapshot.outfit)
        host.set_context(identity=replace(host.snapshot().identity, profile="different-save"))
        self.assert_code("snapshot_identity", core.outfits.preview_snapshot, snapshot)

    def test_snapshot_wrong_version_and_world_refused(self):
        host, core = enabled()
        host.set_context(focus=Focus.OUTFITS)
        value = snapshot_dict(core.outfits.snapshot("Original"))
        value["schema_version"] = 99
        self.assert_code("snapshot_version", parse_snapshot, value)
        value["schema_version"] = 1
        value["world"]["supported"] = False
        self.assert_code("snapshot_world", parse_snapshot, value)


class RestPlanTests(Case):
    def setUp(self):
        self.host, self.core = enabled()
        self.host.set_context(vehicle=PARKED)

    def test_plan_cancel_duplicate_confirmation(self):
        plan = self.core.rest.plan(15)
        self.assertEqual(self.host.advance_calls, 0)
        self.core.rest.cancel(plan.operation_id)
        self.assert_code("rest_plan", self.core.rest.confirm, plan.operation_id)
        plan = self.core.rest.plan(15)
        receipt = self.core.rest.confirm(plan.operation_id)
        self.assertEqual(self.core.rest.confirm(plan.operation_id), receipt)
        self.assertEqual(self.host.advance_calls, 1)

    def test_cooldown_uses_natural_game_time_and_no_rollback_reset(self):
        self.core.rest.rest(15)
        self.assertEqual(self.core.rest.cooldown_remaining(), 30)
        self.assert_code("rest_cooldown", self.core.rest.plan, 15)
        self.host.set_context(game_minutes=400, time_epoch=2)
        self.assertGreater(self.core.rest.cooldown_remaining(), 30)
        self.host.set_context(game_minutes=525, time_epoch=3)
        self.assertEqual(self.core.rest.cooldown_remaining(), 0)
        self.core.rest.rest(15)
        self.assertEqual(self.host.advance_calls, 2)

    def test_stationarity_config_and_stale_plan(self):
        core = Toolkit(self.host, ToolkitConfig(FeatureToggles(rest=True), rest_stationary_ms=15_000))
        self.assert_code("moving_vehicle", core.rest.plan, 15)
        self.host.set_context(vehicle=replace(PARKED, stationary_ms=15_000))
        plan = core.rest.plan(15)
        self.host.set_context(scene_epoch=1)
        self.assert_code("stale_context", core.rest.confirm, plan.operation_id)
        self.assertEqual(self.host.advance_calls, 1)


class PacingAndEventsTests(Case):
    def event(self, host, mechanic=Mechanic.HUNGER, source=DecaySource.PASSIVE, baseline=8):
        context = host.snapshot()
        return DecayEvent("need-event", context.identity, context.time_epoch, 1, 60, mechanic, "synthetic-need", baseline, source, context.world)

    def test_hunger_fatigue_and_time_scaling_are_opt_in_deltas(self):
        host = SimulationRuntime()
        core = Toolkit(host, ToolkitConfig(FeatureToggles(hunger=True), hunger_bps=5_000, hunger_time_bps=15_000))
        self.assertEqual(core.decay.evaluate(self.event(host)).units, 6)
        self.assertEqual(core.decay.evaluate(self.event(host, Mechanic.FATIGUE)).units, 8)
        delta = core.decay.delta(self.event(host))
        self.assertEqual(delta.owned_difference, -2)
        self.assertEqual(delta.baseline_units, 8)

    def test_needs_story_unknown_world_and_missing_capability_passthrough(self):
        host = SimulationRuntime(capabilities=frozenset({Capability.DECAY}))
        core = Toolkit(host, ToolkitConfig(FeatureToggles(hunger=True), hunger_bps=5_000))
        self.assertEqual(core.decay.evaluate(self.event(host)).units, 8)
        self.assertEqual(core.decay.evaluate(self.event(host, source=DecaySource.STORY)).units, 8)
        host = SimulationRuntime()
        core = Toolkit(host, ToolkitConfig(FeatureToggles(hunger=True), hunger_bps=5_000))
        self.assertEqual(core.decay.evaluate(replace(self.event(host), world=WorldStamp())).reason, "stale_event")

    def test_delta_cannot_adjust_story_or_other_contributors(self):
        host = SimulationRuntime()
        context = host.snapshot()
        self.assert_code("delta_source", ContributionDelta, "story", context.identity, context.world, 8, 4, DecaySource.STORY)
        self.assertEqual(ContributionDelta("passive", context.identity, context.world, 8, 4, DecaySource.PASSIVE).owned_difference, -4)
        self.assert_code("invalid_value", ContributionDelta, "zero", context.identity, context.world, 0, 1, DecaySource.PASSIVE)

    def test_bounded_event_history_filters_and_observer_failure(self):
        host = SimulationRuntime()
        context = host.snapshot()
        bus = EventBus(2)
        seen = []
        bus.subscribe("healthy", frozenset({"topic"}), seen.append)
        def fail(_):
            raise RuntimeError("synthetic")
        bus.subscribe("broken", frozenset({"topic"}), fail)
        for i in range(5):
            self.assertEqual(bus.publish("topic", f"operation-{i}", context.identity, context.world, "applied"), ("broken",))
        self.assertEqual(len(bus.history), 2)
        self.assertEqual(len(seen), 5)
        self.assertNotIn("balance", asdict(bus.history[-1]))

    def test_subscriber_recursion_and_host_actions_blocked(self):
        host, core = enabled()
        host.set_context(focus=Focus.ATM)
        core.events.subscribe("recursive", frozenset({"atm.intent"}), lambda _: core.atm.quote("1.00", Direction.DEPOSIT))
        quote = core.atm.quote("1.00", Direction.DEPOSIT)
        self.assertEqual(core.status()["observer_errors"], ["recursive"])
        core.atm.submit(quote.operation_id)
        self.assertEqual(host.transact_calls, 1)

    def test_event_bus_failure_cannot_hide_committed_receipt(self):
        host, core = enabled()
        host.set_context(focus=Focus.ATM)
        quote = core.atm.quote("1.00", Direction.DEPOSIT)
        def fail(*args):
            raise RuntimeError("diagnostic unavailable")
        core.events.publish = fail
        receipt = core.atm.submit(quote.operation_id)
        self.assertEqual(receipt.units, 100)
        self.assertEqual(host.transact_calls, 1)
        self.assertEqual(core.status()["observer_errors"], ["event_bus"])


class SidecarHardeningTests(Case):
    def test_backup_refuses_active_source_transaction_without_creating_output(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with PresetStore(root / "original") as store:
                store.connection.execute("BEGIN IMMEDIATE")
                self.assert_code("backup_busy", store.backup, root / "backup")
                self.assertFalse((root / "backup").exists())
                store.connection.rollback()
    def test_parent_symlink_refused_and_unrelated_target_unchanged(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            target.mkdir()
            (root / "link").symlink_to(target, target_is_directory=True)
            self.assert_code("storage_symlink", PresetStore, root / "link" / "sidecar")
            self.assertEqual(list(target.iterdir()), [])

    def test_optimistic_update_preserves_concurrent_change(self):
        with TemporaryDirectory() as temp, PresetStore(Path(temp)) as store:
            store.put(ALTERNATE)
            other = replace(ALTERNATE, outfit=replace(ALTERNATE.outfit, pieces=tuple(reversed(ALTERNATE.outfit.pieces))))
            store.put(other, replace_existing=True)
            self.assert_code("preset_conflict", store.put_if_unchanged, ALTERNATE, ALTERNATE)
            self.assertEqual(store.get(ALTERNATE.name), other)
            store.put_if_unchanged(ALTERNATE, other)
            self.assertEqual(store.get(ALTERNATE.name), ALTERNATE)

    def test_verified_backup_and_existing_destination_preservation(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with PresetStore(root / "original") as store:
                store.put(ALTERNATE)
                backup = store.backup(root / "backup")
                before = backup.read_bytes()
                self.assert_code("backup_exists", store.backup, root / "backup")
                self.assertEqual(backup.read_bytes(), before)
            with PresetStore(root / "backup") as reopened:
                self.assertEqual(reopened.get(ALTERNATE.name), ALTERNATE)
