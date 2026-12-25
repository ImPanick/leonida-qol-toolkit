from __future__ import annotations

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from scripts.package_vicehook import FILES, package
from tests.support import Case

ROOT = Path(__file__).resolve().parents[1]


class ViceHookDistributionTests(Case):
    def test_real_lua_entry_point_sdk_fixture(self):
        result = subprocess.run([sys.executable, "scripts/test_vicehook.py"], cwd=ROOT, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("assertions passed; actual main.lua loaded", result.stdout)

    def test_mod_package_is_deterministic_and_contains_only_original_sources(self):
        with TemporaryDirectory() as temporary:
            a,b = Path(temporary)/"first.zip", Path(temporary)/"second.zip"
            package(a);package(b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with zipfile.ZipFile(a) as archive:
                self.assertEqual(set(archive.namelist()), {*("scripts/leonida_qol/"+name for name in ("LICENSE", "NOTICE.md", "CC-BY-4.0.txt")), *("scripts/leonida_qol/"+name for name in FILES)})
                for name in FILES:
                    self.assertEqual(archive.read("scripts/leonida_qol/"+name), (ROOT/"game/vicehook/leonida_qol"/name).read_bytes())
            with self.assertRaises(ValueError):
                package(a)

    def test_player_readme_has_exact_requested_sections(self):
        headings = [line for line in (ROOT/"README.md").read_text().splitlines() if line.startswith("## ")]
        self.assertEqual(headings, ["## What is it?", "## What does it do?", "## How to use it in the game?", "## How to install it?"])

    def test_clean_extracted_addon_entry_point_supports_unicode_paths(self):
        with TemporaryDirectory() as temporary:
            destination = Path(temporary) / "Mod checks — 雪"
            mod = destination / "scripts/leonida_qol"
            mod.mkdir(parents=True)
            store = mod / "store.json"
            store.write_bytes(b'{"user_owned":"keep"}\n')
            archive_path = Path(temporary) / "addon.zip"
            package(archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                archive.extractall(destination)
            result = subprocess.run([sys.executable, "scripts/test_vicehook.py", "--mod-root", str(mod)],
                                    cwd=ROOT, capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("assertions passed; actual main.lua loaded", result.stdout)
            self.assertEqual(store.read_bytes(), b'{"user_owned":"keep"}\n')

    def test_game_module_has_no_undocumented_write_or_memory_entry_points(self):
        text = "\n".join((ROOT/"game/vicehook/leonida_qol"/name).read_text() for name in FILES)
        for forbidden in ("mem_read", "mem_string", "game_base", "vh.flow(", "SET_CLOCK", "ADD_TO_CLOCK", "SET_PED", "SET_VEHICLE", "os.execute", "io.open"):
            self.assertNotIn(forbidden, text)
