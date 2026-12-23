from __future__ import annotations

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts.build_native import check_pe, canonical, HEADERS
from tests.support import Case

ROOT = Path(__file__).resolve().parents[1]


class NativeAdapterTests(Case):
    def test_native_contracts_and_actual_dll_entry_point(self):
        result = subprocess.run([sys.executable, "scripts/test_native.py"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Native handling contracts:", result.stdout)
        self.assertIn("actual DllMain/script/menu callbacks, fixture only", result.stdout)

    def test_build_rejects_incorrect_binary_and_canonical_headers(self):
        self.assertEqual(canonical(b"test\r\n\r\n"), b"test\n")
        self.assertEqual(set(HEADERS), {"main.h", "types.h", "nativecaller.h", "natives.h"})
        for data in (b"", b"MZ" + b"\0" * 300, b"not a plugin"):
            with self.assertRaises(ValueError):
                check_pe(data)

    def test_native_source_uses_scoped_exports_and_no_memory_or_reset_calls(self):
        text = "\n".join((ROOT / "game/native" / name).read_text() for name in ("main.cpp", "sdk_bridge.hpp", "toolkit.hpp", "ViceHook.def"))
        for forbidden in ("vehicleHandlingReset(", "memRead(", "memWrite(", "getGameBase(", "hookInstall(", "giveItem(", "giveWeapon(", "gameFieldSet(", "ADD_TO_CLOCK_TIME(", "SetFilePointer("):
            self.assertNotIn(forbidden, text)
