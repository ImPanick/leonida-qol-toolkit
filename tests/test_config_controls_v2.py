from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from leonida_qol import ToolkitConfig, ToolkitError
from leonida_qol.config_editor import ConfigWorkspace, HANDLING_PRESETS, PRESETS
from leonida_qol.controls import Binding, ControlRouter, validate_bindings
from leonida_qol.models import Focus
from tests.support import Case


class WorkspaceTests(Case):
    def test_all_starting_points_preserve_off_defaults(self):
        for name in PRESETS:
            for handling in HANDLING_PRESETS:
                workspace = ConfigWorkspace(name, handling)
                value = workspace.to_dict()
                self.assertFalse(any(value["effective_config"]["features"].values()))
                self.assertEqual(value["divergence"], [])
                self.assertEqual(ConfigWorkspace.from_dict(value).effective(), workspace.effective())

    def test_overrides_win_when_preset_changes(self):
        workspace = ConfigWorkspace().set("relationship_bps", 8_000).set("features.rest", True)
        changed = workspace.select("free_roam", "arcade")
        self.assertEqual(changed.effective().relationship_bps, 8_000)
        self.assertTrue(changed.effective().features.rest)
        self.assertFalse(changed.effective().features.handling)
        self.assertIn("relationship_bps", changed.to_dict()["divergence"])

    def test_each_feature_toggle_is_independent(self):
        for feature in ToolkitConfig().features.__dataclass_fields__:
            value = ConfigWorkspace("balanced").set(f"features.{feature}", True).effective()
            enabled = [name for name in value.features.__dataclass_fields__ if getattr(value.features, name)]
            self.assertEqual(enabled, [feature])

    def test_fine_tune_stock_and_revert_one_module(self):
        workspace = ConfigWorkspace().set("features.atm", True).set("features.handling", True)
        workspace = workspace.set("handling_profile.multipliers.grip", 11_000).set("handling_components.braking", False)
        self.assertEqual(workspace.effective().handling_profile.name, "custom")
        self.assertEqual(workspace.selected_handling_preset, "stock")
        reverted = workspace.reset("handling")
        self.assertTrue(reverted.effective().features.atm)
        self.assertFalse(reverted.effective().features.handling)
        self.assertEqual(reverted.effective().handling_profile.name, "stock")

    def test_per_module_reset_preserves_unrelated_choices(self):
        workspace = ConfigWorkspace("balanced").set("workout_bps", 9_000).set("hunger_bps", 6_000)
        self.assertEqual(workspace.reset("workout").effective().workout_bps, 7_500)
        self.assertEqual(workspace.reset("workout").effective().hunger_bps, 6_000)
        self.assertEqual(workspace.reset().effective(), ConfigWorkspace("balanced").effective())

    def test_all_module_reset_scopes(self):
        for feature in ("atm", "outfits", "rest", "relationships", "workout", "hunger", "fatigue", "handling"):
            workspace = ConfigWorkspace().set(f"features.{feature}", True)
            self.assertEqual(workspace.reset(feature).effective(), ToolkitConfig())
        self.assert_code("config_feature", ConfigWorkspace().reset, "unknown")

    def test_legacy_config_upgrades_without_adding_enabled_features(self):
        legacy = {"schema_version": 1, "features": {"atm": True}, "relationship_bps": 5_000}
        config = ToolkitConfig.from_dict(legacy)
        self.assertEqual(config.to_dict()["schema_version"], 2)
        self.assertFalse(config.features.handling)
        self.assertFalse(config.features.hunger)
        self.assertEqual(ConfigWorkspace.from_config(config).effective(), config)

    def test_import_export_and_effective_preview_tamper(self):
        workspace = ConfigWorkspace("free_roam", "realistic").set("features.handling", True)
        value = json.loads(json.dumps(workspace.to_dict()))
        self.assertEqual(ConfigWorkspace.from_dict(value), workspace)
        value["effective_config"]["features"]["atm"] = True
        self.assert_code("workspace_preview", ConfigWorkspace.from_dict, value)
        value = workspace.to_dict()
        value["effective_config"]["features"]["handling"] = 1
        self.assert_code("workspace_preview", ConfigWorkspace.from_dict, value)

    def test_workspace_file_load_and_flat_roundtrip(self):
        workspace = ConfigWorkspace("balanced", "arcade").set("handling_components.grip", False)
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.json"
            path.write_text(json.dumps(workspace.to_dict()))
            self.assertEqual(ToolkitConfig.load(path), workspace.effective())
        self.assertEqual(ConfigWorkspace.from_config(workspace.effective()).effective(), workspace.effective())

    def test_invalid_edits_are_atomic_and_bounds_checked(self):
        workspace = ConfigWorkspace("balanced")
        for path, value in (("relationship_bps", 0), ("features.atm", 1), ("bogus", True),
                            ("handling_profile.multipliers.grip", 50_000), ("handling_components.grip", "yes"),
                            ("rest_stationary_ms", 1), ("schema_version", 99)):
            with self.subTest(path=path), self.assertRaises(ToolkitError):
                workspace.set(path, value)
        self.assertEqual(workspace, ConfigWorkspace("balanced"))

    def test_combined_time_multiplier_limit(self):
        self.assert_code("combined_multiplier", ToolkitConfig, relationship_bps=20_000, relationship_time_bps=20_000)
        self.assertEqual(ToolkitConfig(relationship_bps=5_000, relationship_time_bps=15_000).relationship_time_bps, 15_000)


class ErgonomicControlsTests(Case):
    def binding(self, action="confirm", controls=("KeyE",), context=Focus.ATM, hold=0):
        return Binding(action, controls, frozenset({context}), hold_ms=hold)

    def test_same_control_reused_in_disjoint_contexts(self):
        bindings = (self.binding(), self.binding("rest", context=Focus.GAME))
        validate_bindings(bindings)
        self.assertEqual(len(ToolkitConfig(controls=bindings).to_dict()["controls"]), 2)

    def test_chord_subset_and_external_reservation_conflicts(self):
        one = self.binding()
        chord = self.binding("alternate", ("Control", "KeyE"))
        self.assert_code("binding_conflict", validate_bindings, (one, chord))
        self.assert_code("binding_conflict", validate_bindings, (one,), (self.binding("external"),))
        validate_bindings((chord, self.binding("other", ("Control", "KeyR"))))

    def test_hold_fires_once_and_requires_new_press(self):
        router = ControlRouter((self.binding(hold=500),))
        self.assertEqual(router.sample(frozenset(), focus=Focus.ATM, monotonic_ms=0), ())
        self.assertEqual(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=10), ())
        self.assertEqual(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=509), ())
        self.assertEqual(len(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=510)), 1)
        self.assertEqual(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=900), ())
        router.sample(frozenset(), focus=Focus.ATM, monotonic_ms=1_000)
        router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=1_010)
        self.assertEqual(len(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=1_510)), 1)

    def test_initial_focus_regain_and_remap_held_keys_do_not_fire(self):
        router = ControlRouter((self.binding(),))
        self.assertEqual(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=0), ())
        router.sample(frozenset(), focus=Focus.ATM, monotonic_ms=1)
        self.assertEqual(len(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=2)), 1)
        router.sample(frozenset({"KeyE"}), focus=Focus.OTHER, monotonic_ms=3)
        self.assertEqual(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=4), ())
        router.remap(self.binding())
        self.assertEqual(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=5), ())

    def test_failed_remap_preserves_bindings(self):
        bindings = (self.binding(), self.binding("cancel", ("Escape",)))
        router = ControlRouter(bindings)
        self.assert_code("binding_conflict", router.remap, self.binding("cancel"))
        self.assertEqual(router.bindings, bindings)

    def test_controller_keyboard_and_clock_rollback(self):
        binding = replace(self.binding(), device="controller")
        router = ControlRouter((binding,))
        router.sample(frozenset(), focus=Focus.ATM, monotonic_ms=10, device="controller")
        self.assertEqual(len(router.sample(frozenset({"KeyE"}), focus=Focus.ATM, monotonic_ms=11, device="controller")), 1)
        self.assert_code("input_time", router.sample, frozenset(), focus=Focus.ATM, monotonic_ms=1)

    def test_binding_json_invalid_and_roundtrip(self):
        binding = self.binding(controls=("Control", "KeyE"), hold=1_000)
        self.assertEqual(Binding.from_dict(binding.to_dict()), binding)
        for value in ({}, {**binding.to_dict(), "contexts": [{}]}, {**binding.to_dict(), "hold_ms": True},
                      {**binding.to_dict(), "device": "global"}, {**binding.to_dict(), "controls": ["KeyE", "KeyE"]}):
            with self.assertRaises(ToolkitError):
                Binding.from_dict(value)
