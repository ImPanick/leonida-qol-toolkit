from __future__ import annotations

from dataclasses import asdict, replace

from leonida_qol import FeatureToggles, OutcomeUnknown, Toolkit, ToolkitConfig, ToolkitError
from leonida_qol.handling_models import ClassScale, HandlingProfile, HandlingSwitches, HandlingValues, compose
from leonida_qol.models import Focus, Mode, RestoreStatus
from leonida_qol.simulation import SimulationRuntime
from tests.support import ALTERNATE, PARKED, Case

CAR = replace(PARKED, vehicle_class="synthetic-sedan", supported=True)


class HandlingTests(Case):
    def core(self, profile="arcade", switches=None, host=None):
        host = host if host is not None else SimulationRuntime()
        host.set_context(vehicle=CAR)
        config = ToolkitConfig(features=FeatureToggles(handling=True), handling_profile=HandlingProfile.named(profile),
                               handling_components=switches if switches is not None else HandlingSwitches())
        return host, Toolkit(host, config)

    def test_all_features_off_performs_no_handling_read_or_write(self):
        host = SimulationRuntime()
        host.set_context(vehicle=CAR)
        toolkit = Toolkit(host, ToolkitConfig(handling_profile=HandlingProfile.named("arcade")))
        self.assert_code("disabled", toolkit.handling.preview)
        self.assertEqual((host.handling_read_calls, host.handling_apply_calls), (0, 0))
        self.assertEqual(host.current_handling, HandlingValues())

    def test_handling_only_does_not_enable_other_modules(self):
        host, core = self.core()
        self.assertEqual([k for k, v in asdict(core.config.features).items() if v], ["handling"])
        original = host.current_handling
        preview = core.handling.preview()
        self.assertNotEqual(preview.proposed, original)
        core.handling.apply(preview.operation_id)
        self.assertEqual(host.current_handling, preview.proposed)
        self.assertEqual(core.handling.disable().status, RestoreStatus.RESTORED)
        self.assertEqual(host.current_handling, original)
        self.assert_code("disabled", core.handling.preview)

    def test_stock_original_preserve_verified_baseline_exactly(self):
        for name in ("stock", "original"):
            host, core = self.core(name)
            baseline = host.current_handling
            preview = core.handling.preview()
            self.assertEqual(preview.proposed, baseline)
            core.handling.apply(preview.operation_id)
            core.close()
            self.assertEqual(host.current_handling, baseline)

    def test_every_component_switch_independently_preserves_baseline(self):
        for component in HandlingSwitches.__dataclass_fields__:
            switches = HandlingSwitches(**{name: name == component for name in HandlingSwitches.__dataclass_fields__})
            host, core = self.core(switches=switches)
            original = asdict(host.current_handling)
            preview = core.handling.preview()
            changed = asdict(preview.proposed)
            for name in original:
                if name != component:
                    self.assertEqual(changed[name], original[name], name)
            core.handling.apply(preview.operation_id)
            self.assertEqual(core.handling.restore().status, RestoreStatus.RESTORED)
            self.assertEqual(host.current_handling, HandlingValues())

    def test_all_subfeatures_off_has_zero_delta(self):
        _, core = self.core(switches=HandlingSwitches(**{k: False for k in HandlingSwitches.__dataclass_fields__}))
        preview = core.handling.preview()
        self.assertEqual(preview.proposed, preview.baseline.values)

    def test_profiles_are_bounded_and_roundtrip(self):
        for name in ("stock", "arcade", "balanced", "realistic", "custom"):
            profile = HandlingProfile.named(name)
            value = profile.to_dict()
            value["class_scales"] = list(value["class_scales"])
            self.assertEqual(HandlingProfile.from_dict(value), profile)
            self.assertTrue(all(7_500 <= n <= 12_500 for n in asdict(profile.multipliers).values()))

    def test_class_scale_and_combined_bounds(self):
        host, _ = self.core()
        baseline = host.read_handling(host.snapshot())
        profile = HandlingProfile("custom", class_scales=(ClassScale("synthetic-sedan", HandlingValues(grip=11_000)),))
        self.assertEqual(compose(baseline, profile, HandlingSwitches()).grip, 11_000)
        self.assertEqual(compose(replace(baseline, vehicle_class="synthetic-sport"), profile, HandlingSwitches()).grip, 10_000)
        self.assert_code("handling_class_bounds", HandlingProfile, "custom", HandlingValues(grip=12_500),
                         (ClassScale("synthetic-sedan", HandlingValues(grip=12_500)),))

    def test_invalid_profiles_and_flags(self):
        for value in (0, 7_499, 12_501, True, 1.5):
            with self.assertRaises(ToolkitError):
                HandlingProfile("custom", HandlingValues(grip=value))
        self.assert_code("handling_stock", HandlingProfile, "stock", HandlingValues(grip=11_000))
        self.assert_code("handling_switch", HandlingSwitches, braking="true")

    def test_missing_baseline_unsupported_vehicle_and_protected_context(self):
        host, core = self.core()
        host.handling_verified = False
        self.assert_code("handling_baseline", core.handling.preview)
        host.handling_verified = True
        for vehicle in (replace(CAR, supported=False), replace(CAR, vehicle_class="unknown"), replace(CAR, protected=True)):
            host.set_context(vehicle=vehicle)
            with self.assertRaises(ToolkitError):
                core.handling.preview()
        self.assertEqual(host.handling_apply_calls, 0)

    def test_stale_preview_does_not_overwrite_other_mod(self):
        host, core = self.core()
        preview = core.handling.preview()
        competing = HandlingValues(grip=9_000)
        host.external_handling_change(competing)
        self.assert_code("stale_context", core.handling.apply, preview.operation_id)
        self.assertEqual(host.current_handling, competing)

    def test_preexisting_other_mod_ownership_is_not_scaled(self):
        host, core = self.core()
        competing = HandlingValues(grip=9_000)
        host.external_handling_change(competing)
        self.assert_code("handling_ownership", core.handling.preview)
        self.assertEqual(host.current_handling, competing)
        self.assertEqual(host.handling_apply_calls, 0)

    def test_restore_does_not_overwrite_competing_change(self):
        host, core = self.core()
        core.handling.apply(core.handling.preview().operation_id)
        competing = HandlingValues(grip=9_500)
        host.external_handling_change(competing)
        self.assertEqual(core.handling.restore().status, RestoreStatus.SUPERSEDED)
        self.assertEqual(host.current_handling, competing)

    def test_restore_deferred_while_moving_online_or_mission(self):
        host, core = self.core()
        core.handling.apply(core.handling.preview().operation_id)
        for context in ({"vehicle": replace(CAR, speed_mm_per_second=5)}, {"vehicle": CAR, "mode": Mode.ONLINE},
                        {"mode": Mode.OFFLINE_SINGLEPLAYER, "mission": True}):
            host.set_context(**context)
            self.assertEqual(core.handling.restore().status, RestoreStatus.DEFERRED)
        self.assert_code("handling_cleanup_pending", core.handling.disable)
        host.set_context(mission=False)
        self.assertEqual(core.handling.disable().status, RestoreStatus.RESTORED)

    def test_vehicle_switch_does_not_apply_global_settings(self):
        host, core = self.core()
        original = host.current_handling
        core.handling.apply(core.handling.preview().operation_id)
        host.set_context(vehicle=replace(CAR, vehicle_id="another-car"))
        self.assertEqual(host.current_handling, original)
        self.assertEqual(core.handling.restore().status, RestoreStatus.DEFERRED)
        host.set_context(vehicle=CAR)
        self.assertEqual(core.handling.restore().status, RestoreStatus.RESTORED)
        self.assertEqual(host.current_handling, original)

    def test_reused_vehicle_generation_is_not_modified(self):
        host, core = self.core()
        core.handling.apply(core.handling.preview().operation_id)
        host.set_context(vehicle=replace(CAR, generation=2))
        self.assertEqual(host.current_handling, HandlingValues())
        self.assertEqual(core.handling.restore().status, RestoreStatus.IDENTITY_CHANGED)

    def test_duplicate_apply_and_stacking_refused(self):
        host, core = self.core()
        preview = core.handling.preview()
        core.handling.apply(preview.operation_id)
        self.assert_code("handling_active", core.handling.apply, preview.operation_id)
        self.assertEqual(host.handling_apply_calls, 1)

    def test_host_handling_command_idempotency_and_collision(self):
        host, core = self.core()
        preview = core.handling.preview()
        lease = host.apply_handling(preview)
        self.assertEqual(host.apply_handling(preview), lease)
        self.assert_code("operation_collision", host.apply_handling, replace(preview, proposed=HandlingValues()))
        host.restore_handling(lease)
        self.assertEqual(host.apply_handling(preview), lease)
        self.assertEqual(host.current_handling, HandlingValues())

    def test_atomic_race_checks_context(self):
        class RaceHost(SimulationRuntime):
            def apply_handling(self, preview):
                self.set_context(mission=True)
                return super().apply_handling(preview)
        host, core = self.core(host=RaceHost())
        preview = core.handling.preview()
        self.assert_code("mission", core.handling.apply, preview.operation_id)
        self.assertEqual(host.current_handling, HandlingValues())

    def test_lost_apply_response_blocks_reapply(self):
        class LostResponse(SimulationRuntime):
            def apply_handling(self, preview):
                super().apply_handling(preview)
                raise OutcomeUnknown("synthetic lost response")
        host, core = self.core(host=LostResponse())
        preview = core.handling.preview()
        with self.assertRaises(OutcomeUnknown):
            core.handling.apply(preview.operation_id)
        self.assertTrue(core.status()["reconciliation_required"]["handling"])
        self.assert_code("handling_active", core.handling.preview)
        self.assertEqual(host.handling_apply_calls, 1)

    def test_cleanup_one_failure_does_not_skip_other_module(self):
        class BrokenOutfitRestore(SimulationRuntime):
            def restore_outfit(self, lease):
                raise OutcomeUnknown("synthetic cleanup loss")
        host, _ = self.core(host=BrokenOutfitRestore())
        config = ToolkitConfig(FeatureToggles(outfits=True, handling=True), handling_profile=HandlingProfile.named("arcade"))
        core = Toolkit(host, config)
        host.set_context(focus=Focus.OUTFITS)
        core.outfits.apply(core.outfits.preview(ALTERNATE).operation_id)
        host.set_context(focus=Focus.GAME)
        core.handling.apply(core.handling.preview().operation_id)
        with self.assertRaises(OutcomeUnknown):
            core.close()
        self.assertEqual(host.current_handling, HandlingValues())
        self.assertEqual(core.cleanup_errors, ("outfits",))
