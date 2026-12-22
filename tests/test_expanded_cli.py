from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from leonida_qol.config_editor import ConfigWorkspace
from leonida_qol.controls import Binding
from leonida_qol.models import Focus
from tests.support import Case

ROOT = Path(__file__).resolve().parents[1]


class ExpandedCLITests(Case):
    def run_cli(self, *arguments):
        return subprocess.run([sys.executable, "-m", "leonida_qol", *arguments], cwd=ROOT,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), capture_output=True, text=True, timeout=20)

    def test_preset_edit_export_import_and_reset_through_entry_point(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            preset, customized, reset = root / "preset.json", root / "custom.json", root / "reset.json"
            result = self.run_cli("config", "preset", "--name", "balanced", "--handling", "arcade", "--output", str(preset))
            self.assertEqual(result.returncode, 0, result.stderr)
            result = self.run_cli("--config", str(preset), "config", "set", "--path", "features.handling", "--value", "true", "--output", str(customized))
            self.assertEqual(result.returncode, 0, result.stderr)
            effective = json.loads(result.stdout)["effective_config"]
            self.assertTrue(effective["features"]["handling"])
            self.assertFalse(effective["features"]["atm"])
            result = self.run_cli("--config", str(customized), "config", "reset", "--feature", "handling", "--output", str(reset))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(any(json.loads(result.stdout)["effective_config"]["features"].values()))
            valid = self.run_cli("--config", str(customized), "config", "validate")
            self.assertEqual(valid.returncode, 0, valid.stderr)
            self.assertIn("features.handling", json.loads(valid.stdout)["divergence"])
            imported = self.run_cli("config", "import", "--file", str(customized))
            self.assertEqual(imported.returncode, 0, imported.stderr)
            self.assertEqual(json.loads(imported.stdout)["effective_config"], effective)

    def test_existing_config_never_overwritten(self):
        with TemporaryDirectory() as temp:
            output = Path(temp) / "settings.json"
            output.write_text("preserve this user file")
            result = self.run_cli("config", "export", "--output", str(output))
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stderr)["error"], "config_write")
            self.assertEqual(output.read_text(), "preserve this user file")

    def test_config_bounds_and_newer_version_errors_are_structured(self):
        for path, value in (("hunger_bps", "0"), ("handling_profile.multipliers.grip", "20000"), ("features.rest", '"yes"')):
            result = self.run_cli("config", "set", "--path", path, "--value", value)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("error", json.loads(result.stderr))

    def test_controls_external_conflict_from_cli(self):
        binding = Binding("confirm", ("KeyE",), frozenset({Focus.ATM}))
        workspace = ConfigWorkspace().set("controls", [binding.to_dict()])
        with TemporaryDirectory() as temp:
            config = Path(temp) / "settings.json"
            reserved = Path(temp) / "reserved.json"
            config.write_text(json.dumps(workspace.to_dict()))
            reserved.write_text(json.dumps([{**binding.to_dict(), "action": "another-mod"}]))
            result = self.run_cli("--config", str(config), "controls", "--reserved-file", str(reserved))
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stderr)["error"], "binding_conflict")
            self.assertEqual(self.run_cli("--config", str(config), "controls").returncode, 0)

    def test_offline_intent_prepare_confirm_cancel_restart(self):
        with TemporaryDirectory() as temp:
            args = ("--data-dir", temp, "intents")
            prepared = self.run_cli(*args, "prepare", "--id", "offline-test", "--amount", "12,34", "--format", "comma", "--direction", "deposit")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            self.assertEqual(json.loads(prepared.stdout)["intent"]["units"], 1_234)
            self.assertFalse(json.loads(prepared.stdout)["host_action_submitted"])
            confirmed = self.run_cli(*args, "confirm", "offline-test")
            self.assertEqual(confirmed.returncode, 0, confirmed.stderr)
            self.assertEqual(json.loads(confirmed.stdout)["intents"][0]["state"], "confirmed")
            cancelled = self.run_cli(*args, "cancel", "offline-test")
            self.assertEqual(cancelled.returncode, 0, cancelled.stderr)
            self.assertEqual(json.loads(self.run_cli(*args, "list").stdout)["intents"][0]["state"], "cancelled")

    def test_intents_have_no_execute_command(self):
        result = self.run_cli("intents", "execute", "anything")
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)

    def test_feature_matrix_distinguishes_candidates_and_portable_only(self):
        result = self.run_cli("features")
        self.assertEqual(result.returncode, 0, result.stderr)
        records = {row["feature"]: row for row in json.loads(result.stdout)["features"]}
        self.assertTrue(records["handling"]["portable_logic"])
        self.assertFalse(records["phone_notifications"]["portable_logic"])
        self.assertEqual(records["travel_hud"]["runtime_reason"], "candidate_no_supported_api")
        self.assertTrue(all(not row["native_verified"] for row in records.values()))

    def test_handling_profiles_cli_only_emits_abstract_values(self):
        for name in ("stock", "arcade", "balanced", "realistic", "custom"):
            result = self.run_cli("handling-profile", "--name", name)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["profile"]["name"], name)
            self.assertFalse(json.loads(result.stdout)["native_verified"])

    def test_expanded_demo_runs_handling_needs_intents_and_resets(self):
        result = self.run_cli("demo")
        self.assertEqual(result.returncode, 0, result.stderr)
        value = json.loads(result.stdout)
        self.assertTrue(value["handling"]["changed"])
        self.assertTrue(value["handling"]["baseline_restored"])
        self.assertEqual(value["needs"], {"baseline_units_each": 8, "hunger": 6, "fatigue": 4, "timers_created": 0})
        self.assertTrue(value["durable_intents"]["receipt_survives_restart_without_resubmission"])
        self.assertTrue(value["durable_intents"]["unknown_outcome_blocks_after_restart"])
        self.assertTrue(value["configuration_editing"]["reset_restores_starting_point"])
        self.assertFalse(value["configuration_editing"]["unrelated_atm_enabled"])

    def test_sidecar_check_backup_real_cli(self):
        with TemporaryDirectory() as temp:
            data, backup = Path(temp) / "data", Path(temp) / "backup"
            missing = self.run_cli("--data-dir", str(data), "data", "check")
            self.assertEqual(missing.returncode, 2)
            self.assertFalse(data.exists())
            put = self.run_cli("--data-dir", str(data), "presets", "put", "--file", str(ROOT / "docs/preset-example.json"))
            self.assertEqual(put.returncode, 0, put.stderr)
            checked = self.run_cli("--data-dir", str(data), "data", "check")
            self.assertEqual(json.loads(checked.stdout)["preset_count"], 1)
            backed_up = self.run_cli("--data-dir", str(data), "data", "backup", "--destination", str(backup))
            self.assertEqual(backed_up.returncode, 0, backed_up.stderr)
            exported = self.run_cli("--data-dir", str(data), "presets", "export")
            restored = self.run_cli("--data-dir", str(backup), "presets", "export")
            self.assertEqual(exported.stdout, restored.stdout)
