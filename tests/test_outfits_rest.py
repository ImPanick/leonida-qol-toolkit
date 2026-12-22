from __future__ import annotations

from dataclasses import replace

from leonida_qol import FeatureToggles, OutcomeUnknown, Toolkit, ToolkitConfig, ToolkitError
from leonida_qol.models import Focus, Mode, Outfit, Piece, Preset, RestoreStatus, SlotOptions, Wardrobe
from leonida_qol.simulation import SimulationRuntime
from tests.support import ALTERNATE, PARKED, Case, enabled


class OutfitTests(Case):
    def setUp(self):
        self.host, self.toolkit = enabled()
        self.host.set_context(focus=Focus.OUTFITS)
        self.original = self.toolkit.outfits.capture("Original")

    def apply(self):
        preview = self.toolkit.outfits.preview(ALTERNATE)
        return self.toolkit.outfits.apply(preview.operation_id)

    def test_capture_preview_apply_restore(self):
        preview = self.toolkit.outfits.preview(ALTERNATE)
        self.assertEqual(self.host.current_outfit, self.original.outfit)
        self.assertEqual(preview.previous, self.original.outfit)
        lease = self.toolkit.outfits.apply(preview.operation_id)
        self.assertEqual(self.host.current_outfit, ALTERNATE.outfit)
        result = self.toolkit.outfits.restore(lease.token)
        self.assertEqual(result.status, RestoreStatus.RESTORED)
        self.assertEqual(self.host.current_outfit, self.original.outfit)
        self.assertEqual(self.toolkit.outfits.restore(lease.token).status, RestoreStatus.CLOSED)

    def test_wrong_character_locked_item_and_missing_slot_refused(self):
        bad = (
            Preset("Wrong", replace(ALTERNATE.outfit, model="other-model")),
            Preset("Locked", Outfit("synthetic-model", (Piece("top", "locked-shirt"), Piece("legs", "synthetic-shorts")))),
            Preset("Partial", Outfit("synthetic-model", (Piece("top", "synthetic-shirt"),))),
        )
        for preset, code in zip(bad, ("character_mismatch", "locked_item", "invalid_slots")):
            self.assert_code(code, self.toolkit.outfits.preview, preset)
        self.assertEqual(self.host.apply_calls, 0)

    def test_duplicate_slots_and_unclean_names_refused(self):
        self.assert_code("duplicate_slot", Outfit, "synthetic-model", (Piece("top", "a"), Piece("top", "b")))
        for name in ("", " name", "a/b", "a\\b", "bad\nname", "x" * 65):
            with self.assertRaises(ToolkitError):
                Preset(name, ALTERNATE.outfit)

    def test_stale_preview_and_duplicate_apply_do_not_mutate(self):
        preview = self.toolkit.outfits.preview(ALTERNATE)
        self.host.set_context(scene_epoch=1)
        self.assert_code("stale_context", self.toolkit.outfits.apply, preview.operation_id)
        self.assert_code("outfit_preview", self.toolkit.outfits.apply, preview.operation_id)
        self.assertEqual(self.host.current_outfit, self.original.outfit)

    def test_active_lease_prevents_stacking(self):
        lease = self.apply()
        preview = self.toolkit.outfits.preview(self.original)
        self.assert_code("outfit_active", self.toolkit.outfits.apply, preview.operation_id)
        self.toolkit.outfits.restore(lease.token)

    def test_restore_preserves_other_mod_changes_even_if_items_equal(self):
        lease = self.apply()
        self.host.external_outfit_change(ALTERNATE.outfit)
        self.assertEqual(self.toolkit.outfits.restore(lease.token).status, RestoreStatus.SUPERSEDED)
        self.assertEqual(self.host.current_outfit, ALTERNATE.outfit)

    def test_scene_interruption_deferred_until_safe(self):
        lease = self.apply()
        self.host.set_context(cutscene=True, scene_epoch=1)
        self.assertEqual(self.toolkit.outfits.restore(lease.token).status, RestoreStatus.DEFERRED)
        self.assertEqual(self.host.current_outfit, ALTERNATE.outfit)
        self.host.set_context(cutscene=False, focus=Focus.GAME)
        self.assertEqual(self.toolkit.outfits.restore(lease.token).status, RestoreStatus.RESTORED)

    def test_death_generation_and_slot_changes_never_restore_to_new_identity(self):
        for change in ("generation", "profile", "character", "session"):
            with self.subTest(change=change):
                host, core = enabled()
                host.set_context(focus=Focus.OUTFITS)
                lease = core.outfits.apply(core.outfits.preview(ALTERNATE).operation_id)
                identity = host.snapshot().identity
                value = identity.generation + 1 if change == "generation" else f"new-{change}"
                host.set_context(identity=replace(identity, **{change: value}))
                self.assertEqual(core.outfits.restore(lease.token).status, RestoreStatus.IDENTITY_CHANGED)
                self.assertEqual(host.current_outfit, ALTERNATE.outfit)

    def test_unsafe_shutdown_reports_pending_then_allows_safe_cleanup(self):
        lease = self.apply()
        self.host.set_context(mode=Mode.ONLINE)
        results = self.toolkit.close()
        self.assertEqual(results[0].status, RestoreStatus.DEFERRED)
        self.assertEqual(self.toolkit.outfits.pending_tokens, (lease.token,))
        self.assertEqual(self.host.current_outfit, ALTERNATE.outfit)
        self.host.set_context(mode=Mode.OFFLINE_SINGLEPLAYER, alive=False)
        self.assertEqual(self.toolkit.outfits.restore(lease.token).status, RestoreStatus.DEFERRED)
        self.host.set_context(alive=True)
        self.assertEqual(self.toolkit.outfits.restore(lease.token).status, RestoreStatus.RESTORED)

    def test_lost_unlock_prevents_invalid_restore(self):
        lease = self.apply()
        self.host.set_wardrobe(Wardrobe("synthetic-model", (
            SlotOptions("top", frozenset({"synthetic-jacket"})),
            SlotOptions("legs", frozenset({"synthetic-shorts"})),
        )))
        self.assertEqual(self.toolkit.outfits.restore(lease.token).status, RestoreStatus.ORIGINAL_INVALID)
        self.assertEqual(self.host.current_outfit, ALTERNATE.outfit)

    def test_keep_explicitly_releases_undo(self):
        lease = self.apply()
        self.toolkit.outfits.keep(lease.token)
        self.assertEqual(self.toolkit.close(), ())
        self.assertEqual(self.host.current_outfit, ALTERNATE.outfit)

    def test_close_restores_owned_state(self):
        self.apply()
        self.assertEqual(self.toolkit.close()[0].status, RestoreStatus.RESTORED)
        self.assertEqual(self.host.current_outfit, self.original.outfit)

    def test_host_rechecks_mission_at_application(self):
        class RaceHost(SimulationRuntime):
            def apply_outfit(self, preview):
                self.set_context(mission=True)
                return super().apply_outfit(preview)
        host, core = enabled(RaceHost())
        host.set_context(focus=Focus.OUTFITS)
        preview = core.outfits.preview(ALTERNATE)
        original = host.current_outfit
        self.assert_code("mission", core.outfits.apply, preview.operation_id)
        self.assertEqual(host.current_outfit, original)

    def test_unknown_application_blocks_new_changes(self):
        class LostLeaseHost(SimulationRuntime):
            def apply_outfit(self, preview):
                super().apply_outfit(preview)
                raise OutcomeUnknown("lost lease response")
        host, core = enabled(LostLeaseHost())
        host.set_context(focus=Focus.OUTFITS)
        preview = core.outfits.preview(ALTERNATE)
        with self.assertRaises(OutcomeUnknown):
            core.outfits.apply(preview.operation_id)
        self.assert_code("outfit_uncertain", core.outfits.preview, ALTERNATE)
        self.assertEqual(host.apply_calls, 1)
        self.assertTrue(core.status()["reconciliation_required"]["outfits"])


class RestTests(Case):
    def setUp(self):
        self.host, self.toolkit = enabled()
        self.host.set_context(vehicle=PARKED)

    def test_bounded_rest_and_notification(self):
        seen = []
        self.toolkit.rest.subscribe("test", seen.append)
        result = self.toolkit.rest.rest(480)
        self.assertEqual((result.jump.before_minutes, result.jump.after_minutes), (480, 960))
        self.assertEqual(result.jump.time_epoch, 1)
        self.assertEqual(seen, [result.jump])
        self.assertEqual(result.observer_errors, ())

    def test_invalid_minutes_refused_without_host_call(self):
        for minutes in (0, -1, 14, 16, 481, True, 30.0):
            with self.assertRaises(ToolkitError):
                self.toolkit.rest.rest(minutes)
        self.assertEqual(self.host.advance_calls, 0)

    def test_stationarity_seat_parked_and_protected_checks(self):
        vehicles = [None, replace(PARKED, parked=False), replace(PARKED, speed_mm_per_second=1),
                    replace(PARKED, stationary_ms=4_999), replace(PARKED, safe_seat=False),
                    replace(PARKED, protected=True), replace(PARKED, speed_mm_per_second=True)]
        for vehicle in vehicles:
            self.host.set_context(vehicle=vehicle)
            with self.assertRaises(ToolkitError):
                self.toolkit.rest.rest(15)
        self.assertEqual(self.host.advance_calls, 0)

    def test_unsafe_contexts_and_menu_focus_refused(self):
        for change in ({"mission": True}, {"cutscene": True}, {"threatened": True}, {"pursuit": True},
                       {"paused": True}, {"alive": False}, {"mode": Mode.ONLINE}, {"mode": Mode.UNKNOWN}, {"focus": Focus.OTHER}):
            host, core = enabled()
            host.set_context(vehicle=PARKED, **change)
            with self.assertRaises(ToolkitError):
                core.rest.rest(15)
            self.assertEqual(host.advance_calls, 0)

    def test_observer_failure_does_not_replay_rest(self):
        def fail(_):
            raise RuntimeError("synthetic observer failed")
        seen = []
        self.toolkit.rest.subscribe("broken", fail)
        self.toolkit.rest.subscribe("healthy", seen.append)
        result = self.toolkit.rest.rest(15)
        self.assertEqual(result.observer_errors, ("broken",))
        self.assertEqual(len(seen), 1)
        self.assertEqual(self.host.advance_calls, 1)

    def test_observers_cannot_recursively_advance_time(self):
        self.toolkit.rest.subscribe("recursive", lambda _: self.toolkit.rest.rest(15))
        result = self.toolkit.rest.rest(15)
        self.assertEqual(result.observer_errors, ("recursive",))
        self.assertEqual(self.host.advance_calls, 1)
        self.assertEqual(self.host.snapshot().game_minutes, 495)

    def test_observer_cannot_restore_appearance_during_time_jump(self):
        self.host.set_context(focus=Focus.OUTFITS)
        lease = self.toolkit.outfits.apply(self.toolkit.outfits.preview(ALTERNATE).operation_id)
        self.host.set_context(focus=Focus.GAME)
        self.toolkit.rest.subscribe("appearance", lambda _: self.toolkit.outfits.restore(lease.token))
        result = self.toolkit.rest.rest(15)
        self.assertEqual(result.observer_errors, ("appearance",))
        self.assertEqual(self.host.current_outfit, ALTERNATE.outfit)
        self.assertEqual(self.toolkit.outfits.restore(lease.token).status, RestoreStatus.RESTORED)

    def test_host_rechecks_vehicle_before_time_advance(self):
        class RaceHost(SimulationRuntime):
            def advance_time(self, request):
                self.set_context(vehicle=replace(PARKED, speed_mm_per_second=100))
                return super().advance_time(request)
        host, core = enabled(RaceHost())
        host.set_context(vehicle=PARKED)
        self.assert_code("stale_context", core.rest.rest, 15)
        self.assertEqual(host.snapshot().game_minutes, 480)

    def test_unknown_time_outcome_blocks_retry(self):
        self.host.fail_after_time_advance = True
        with self.assertRaises(OutcomeUnknown):
            self.toolkit.rest.rest(15)
        self.assert_code("rest_uncertain", self.toolkit.rest.rest, 15)
        self.assertEqual(self.host.advance_calls, 1)
        self.assertEqual(self.host.snapshot().game_minutes, 495)

    def test_invalid_time_receipt_after_commit_blocks_retry(self):
        class BadReceiptHost(SimulationRuntime):
            def advance_time(self, request):
                return replace(super().advance_time(request), time_epoch=True)
        host, core = enabled(BadReceiptHost())
        host.set_context(vehicle=PARKED)
        with self.assertRaises(OutcomeUnknown):
            core.rest.rest(15)
        self.assert_code("rest_uncertain", core.rest.rest, 15)
        self.assertEqual(host.advance_calls, 1)

    def test_feature_toggle_and_configured_maximum(self):
        core = Toolkit(self.host, ToolkitConfig(FeatureToggles(atm=True)))
        self.assert_code("disabled", core.rest.rest, 15)
        core = Toolkit(self.host, ToolkitConfig(FeatureToggles(rest=True), max_rest_minutes=60))
        with self.assertRaises(ToolkitError):
            core.rest.rest(75)
        self.assertEqual(core.rest.rest(60).jump.after_minutes, 540)

    def test_observer_count_and_unsubscribe(self):
        for number in range(15):
            self.toolkit.rest.subscribe(f"observer-{number}", lambda _: None)
        self.assert_code("observer", self.toolkit.rest.subscribe, "too-many", lambda _: None)
        self.toolkit.rest.unsubscribe("observer-0")
        self.toolkit.rest.subscribe("replacement", lambda _: None)
