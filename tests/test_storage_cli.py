from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from leonida_qol import ToolkitError
from leonida_qol.storage import PresetStore, preset_dict
from tests.support import ALTERNATE, Case

ROOT = Path(__file__).resolve().parents[1]


class StorageTests(Case):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.directory = Path(self.temp.name) / "sidecar"

    def tearDown(self):
        self.temp.cleanup()

    def test_unicode_restart_export_and_import(self):
        with PresetStore(self.directory) as store:
            store.put(ALTERNATE)
            exported = store.export_json()
        with PresetStore(self.directory) as reopened:
            self.assertEqual(reopened.get(ALTERNATE.name), ALTERNATE)
        with PresetStore(self.directory.parent / "restored") as restored:
            self.assertEqual(restored.import_json(exported), 1)
            self.assertEqual(restored.list(), (ALTERNATE,))

    def test_explicit_replace_and_delete(self):
        with PresetStore(self.directory) as store:
            store.put(ALTERNATE)
            self.assert_code("preset_exists", store.put, ALTERNATE)
            store.put(ALTERNATE, replace_existing=True)
            store.delete(ALTERNATE.name)
            self.assertEqual(store.list(), ())
            self.assert_code("preset_missing", store.delete, ALTERNATE.name)

    def test_malformed_import_changes_nothing(self):
        with PresetStore(self.directory) as store:
            store.put(ALTERNATE)
            before = store.export_json()
            for value in ({"schema_version": 2, "presets": []}, {"schema_version": True, "presets": []},
                          {"schema_version": 1, "presets": [{"name": "New"}]},
                          {"schema_version": 1, "presets": [preset_dict(ALTERNATE)] * 2},
                          {"schema_version": 1, "presets": [], "unknown": True}):
                with self.assertRaises(ToolkitError):
                    store.import_json(json.dumps(value))
                self.assertEqual(store.export_json(), before)

    def test_duplicate_conflict_rolls_back_entire_import(self):
        with PresetStore(self.directory) as store:
            store.put(ALTERNATE)
            new = replace(ALTERNATE, name="Before conflict")
            value = {"schema_version": 1, "presets": [preset_dict(new), preset_dict(ALTERNATE)]}
            self.assert_code("preset_exists", store.import_json, json.dumps(value))
            self.assertEqual(store.list(), (ALTERNATE,))

    def test_newer_schema_and_corrupt_database_preserved(self):
        self.directory.mkdir()
        path = self.directory / "toolkit.sqlite3"
        with sqlite3.connect(path) as connection:
            connection.execute("PRAGMA user_version = 9")
        before = path.read_bytes()
        self.assert_code("storage_version", PresetStore, self.directory)
        self.assertEqual(path.read_bytes(), before)
        path.write_bytes(b"not a SQLite database")
        self.assert_code("storage_open", PresetStore, self.directory)
        self.assertEqual(path.read_bytes(), b"not a SQLite database")

    def test_unknown_schema_is_not_reset(self):
        self.directory.mkdir()
        path = self.directory / "toolkit.sqlite3"
        with sqlite3.connect(path) as connection:
            connection.execute("CREATE TABLE unrelated (value TEXT)")
            connection.execute("PRAGMA user_version = 1")
        before = path.read_bytes()
        self.assert_code("storage_schema", PresetStore, self.directory)
        self.assertEqual(path.read_bytes(), before)

    def test_bad_stored_payload_is_reported(self):
        with PresetStore(self.directory) as store:
            store.put(ALTERNATE)
            with store.connection:
                store.connection.execute("UPDATE presets SET payload='{}'")
            self.assert_code("preset_schema", store.list)

    def test_symlink_database_is_refused(self):
        self.directory.mkdir()
        target = self.directory.parent / "unrelated.data"
        target.write_bytes(b"unrelated")
        (self.directory / "toolkit.sqlite3").symlink_to(target)
        self.assert_code("storage_symlink", PresetStore, self.directory)
        self.assertEqual(target.read_bytes(), b"unrelated")

    def test_lock_and_readonly_fail_without_losing_data(self):
        with PresetStore(self.directory) as first, PresetStore(self.directory, timeout=0.01) as second:
            first.put(ALTERNATE)
            first.connection.execute("BEGIN EXCLUSIVE")
            self.assert_code("storage_write", second.put, replace(ALTERNATE, name="Locked write"))
            first.connection.rollback()
            second.connection.execute("PRAGMA query_only=ON")
            self.assert_code("storage_write", second.put, replace(ALTERNATE, name="Readonly write"))
            self.assertEqual(first.list(), (ALTERNATE,))

    def test_database_full_rolls_back_transaction(self):
        with PresetStore(self.directory) as store:
            store.put(ALTERNATE)
            before = store.export_json()
            pages = store.connection.execute("PRAGMA page_count").fetchone()[0]
            store.connection.execute(f"PRAGMA max_page_count={pages}")
            value = {"schema_version": 1, "presets": [preset_dict(replace(ALTERNATE, name=f"Preset-{i:04d}")) for i in range(100)]}
            self.assert_code("storage_write", store.import_json, json.dumps(value))
            self.assertEqual(store.export_json(), before)

    def test_two_writers_serialize(self):
        with PresetStore(self.directory):
            pass
        def write(index):
            with PresetStore(self.directory) as store:
                store.put(replace(ALTERNATE, name=f"Writer-{index}"))
        with ThreadPoolExecutor(2) as executor:
            list(executor.map(write, [1, 2]))
        with PresetStore(self.directory) as store:
            self.assertEqual([p.name for p in store.list()], ["Writer-1", "Writer-2"])

    def test_closed_store_refuses_work(self):
        store = PresetStore(self.directory)
        store.close()
        self.assert_code("storage_closed", store.list)


class CLITests(Case):
    def run_cli(self, *arguments):
        environment = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "leonida_qol", *arguments], cwd=ROOT, env=environment,
                              capture_output=True, text=True, timeout=20)

    def test_status_through_module_entry_point(self):
        result = self.run_cli("status")
        self.assertEqual(result.returncode, 0, result.stderr)
        value = json.loads(result.stdout)
        self.assertEqual(value["host_kind"], "unsupported")
        self.assertFalse(any(value["configuration"]["features"].values()))
        self.assertFalse(value["native_adapter_included"])

    def test_demo_entry_point_is_deterministic(self):
        first = self.run_cli("demo")
        second = self.run_cli("demo")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, second.stdout)
        value = json.loads(first.stdout)
        self.assertEqual(value["evidence"], "synthetic_only")
        self.assertEqual(value["atm"]["host_submissions"], 1)
        self.assertTrue(value["outfits"]["original_restored"])
        self.assertEqual(value["rest"]["notifications"], 1)
        self.assertEqual(value["decay"], {"relationship_units": 4, "workout_units": 15, "story_units": 7, "other_contribution_units": 3})

    def test_demo_without_python_socket_access(self):
        program = "import socket,runpy,sys; socket.socket=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('network blocked')); socket.create_connection=socket.socket; sys.argv=['leonida_qol','demo']; runpy.run_module('leonida_qol',run_name='__main__')"
        result = subprocess.run([sys.executable, "-c", program], cwd=ROOT, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["evidence"], "synthetic_only")

    def test_amount_and_invalid_amount_exit_codes(self):
        valid = self.run_cli("amount", "12,34", "--format", "comma")
        self.assertEqual(valid.returncode, 0)
        self.assertEqual(json.loads(valid.stdout)["minor_units"], 1_234)
        invalid = self.run_cli("amount", "1e10")
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(json.loads(invalid.stderr)["error"], "amount_syntax")

    def test_invalid_config_fails_with_json_error(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text('{"schema_version":1,"features":{"atm":"yes"}}')
            result = self.run_cli("--config", str(path), "status")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stderr)["error"], "invalid_config")

    def test_preset_cli_restart_backup_restore_and_unrelated_file(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / "sidecar"
            unrelated = Path(tmp) / "game-save-synthetic.bin"
            unrelated.write_bytes(b"must remain unchanged")
            source = Path(tmp) / "preset.json"
            source.write_text(json.dumps(preset_dict(ALTERNATE)))
            put = self.run_cli("--data-dir", str(directory), "presets", "put", "--file", str(source))
            self.assertEqual(put.returncode, 0, put.stderr)
            exported = self.run_cli("--data-dir", str(directory), "presets", "export")
            self.assertEqual(exported.returncode, 0, exported.stderr)
            backup = Path(tmp) / "backup.json"
            backup.write_text(exported.stdout)
            restored = self.run_cli("--data-dir", str(Path(tmp) / "restored"), "presets", "import", "--file", str(backup))
            self.assertEqual(restored.returncode, 0, restored.stderr)
            self.assertEqual(json.loads(restored.stdout)["imported"], 1)
            deleted = self.run_cli("--data-dir", str(directory), "presets", "delete", ALTERNATE.name)
            self.assertEqual(deleted.returncode, 0)
            self.assertEqual(unrelated.read_bytes(), b"must remain unchanged")
