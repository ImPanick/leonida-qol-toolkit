from __future__ import annotations

import json
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import warnings
import zipfile

from scripts.audit_distribution import audit
from scripts.distribution_policy import (
    inventory, inspect_pe, native_directory, native_manifest, native_notices,
    NATIVE_MEMBERS, SDK_EXPORTS, verify_native, verify_source, verify_wheel, zip_entries,
)
from tests.support import Case

ROOT = Path(__file__).resolve().parents[1]


def synthetic_pe(dll: str = "ViceHook.dll", symbol: str = "scriptRegister") -> bytes:
    """Original inert PE structure for the static inspector; never loaded/executed."""
    data = bytearray(0x600);data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80);data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HH", data, 0x84, 0x8664, 1)
    struct.pack_into("<HH", data, 0x94, 0xF0, 0x2000)
    struct.pack_into("<H", data, 0x98, 0x20B)
    struct.pack_into("<I", data, 0x98 + 108, 16)
    struct.pack_into("<II", data, 0x98 + 120, 0x1000, 40)
    struct.pack_into("<IIII", data, 0x188 + 8, 0x400, 0x1000, 0x400, 0x200)
    struct.pack_into("<IIIII", data, 0x200, 0x1040, 0, 0, 0x1080, 0x1040)
    struct.pack_into("<Q", data, 0x240, 0x10C0)
    encoded = dll.encode() + b"\0";data[0x280:0x280 + len(encoded)] = encoded
    encoded = symbol.encode() + b"\0";data[0x2C2:0x2C2 + len(encoded)] = encoded
    return bytes(data)


def native_entries() -> dict[str, bytes]:
    result = {"LeonidaQoL.asi": synthetic_pe(), **native_notices((ROOT / "docs/licenses/VICEHOOK-SDK-MIT.txt").read_bytes())}
    result["package-manifest.json"] = native_manifest(result)
    return result


class DistributionPolicyTests(Case):
    def test_license_inventory_and_scoped_notices_match_public_contracts(self):
        approved = inventory()
        self.assertEqual(approved["native_sdk"]["version"], "0.31.0")
        self.assertEqual(approved["legacy_lua"]["sdk_version"], "0.16.0")
        self.assertFalse(approved["native_sdk"]["runtime_bundled"])
        notice = (ROOT / "NOTICE.md").read_text()
        for value in ("NativeDB contributors", "505c54a", "Creative Commons Attribution 4.0", "game/native/sdk_bridge.hpp", "independently authored", "not a Rockstar"):
            self.assertIn(value, notice)
        declarations = set(re.findall(r"^    (\w+)$", (ROOT / "game/native/ViceHook.def").read_text(), re.M))
        self.assertEqual(declarations, SDK_EXPORTS)

    def test_static_pe_inspector_accepts_contract_and_rejects_other_imports_or_corruption(self):
        self.assertEqual(inspect_pe(synthetic_pe()), {"vicehook.dll": ["scriptRegister"]})
        damaged = bytearray(synthetic_pe());struct.pack_into("<Q", damaged, 0x240, 1 << 63)
        unbacked = bytearray(synthetic_pe());struct.pack_into("<I", unbacked, 0x20C, 0xFFFFFF00)
        for data in (synthetic_pe("wininet.dll"), synthetic_pe(symbol="memWrite"), bytes(damaged), bytes(unbacked), synthetic_pe()[:700]):
            with self.assertRaises(ValueError):
                inspect_pe(data)

    def test_native_owned_plugin_allowlist_requires_every_exact_notice_and_manifest(self):
        entries = native_entries()
        self.assertEqual(set(entries), NATIVE_MEMBERS)
        self.assertFalse(verify_native(entries)["live_game_verified"])
        for name in ("ViceHook.dll", "ViceMenu.asi", "game.exe", "assets.rpf", "nested.zip", "leaked.bin"):
            with self.assertRaises(ValueError):
                verify_native({**entries, name: b"unreviewed"})
        for name in ("NOTICE.md", "CC-BY-4.0.txt", "MINGW-W64-NOTICES.txt", "LeonidaQoL.SDK-LICENSE.txt"):
            with self.assertRaises(ValueError):
                verify_native({key: value for key, value in entries.items() if key != name})
            with self.assertRaises(ValueError):
                verify_native({**entries, name: b"altered"})
        with self.assertRaises(ValueError):
            verify_native({**entries, "package-manifest.json": b"{}"})

    def test_native_directory_and_uploaded_zip_are_checked_without_loading_plugin(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary);stage = path / "stage";stage.mkdir()
            for name, data in native_entries().items():
                (stage / name).write_bytes(data)
            self.assertEqual(len(native_directory(stage)), 11)
            self.assertEqual(audit("native-dir", stage)["files"], 11)
            archive = path / "artifact.zip"
            with zipfile.ZipFile(archive, "x") as z:
                for name, data in native_entries().items():
                    z.writestr(name, data)
            self.assertEqual(audit("native-zip", archive)["files"], 11)
            (stage / "foreign.dll").symlink_to(stage / "LeonidaQoL.asi")
            with self.assertRaises(ValueError):
                native_directory(stage)

    def test_zip_rejects_traversal_duplicate_case_collision_links_and_oversized_inventory(self):
        with TemporaryDirectory() as temporary:
            for index, names in enumerate((("../outside",), ("C:/outside",), ("a", "a"), ("a", "A"), tuple(f"x{i}" for i in range(501)))):
                path = Path(temporary) / f"bad-{index}.zip"
                with warnings.catch_warnings(), zipfile.ZipFile(path, "x") as z:
                    warnings.simplefilter("ignore", UserWarning)
                    for name in names:
                        z.writestr(name, b"fixture")
                with self.assertRaises(ValueError):
                    zip_entries(path)
            path = Path(temporary) / "link.zip"
            with zipfile.ZipFile(path, "x") as z:
                item = zipfile.ZipInfo("link");item.external_attr = 0o120777 << 16
                z.writestr(item, "target")
            with self.assertRaises(ValueError):
                zip_entries(path)

    def test_source_requires_legal_scope_and_rejects_unreviewed_file_classes(self):
        entries = {name: (ROOT / name).read_bytes() for name in ("LICENSE", "NOTICE.md")}
        verify_source(entries)
        with self.assertRaises(ValueError):
            verify_source({"LICENSE": entries["LICENSE"]})
        for name in ("game/native/ViceHook.dll", "docs/game.rpf", "docs/leak.bin", "docs/licenses/unreviewed.txt", "docs/runner.zip"):
            with self.assertRaises(ValueError):
                verify_source({**entries, name: b"fixture"})
        with self.assertRaises(ValueError):
            verify_source({**entries, "game/native/main.cpp": b"fixture"})

    def test_wheel_original_sources_and_license_metadata_cannot_hide_binaries(self):
        prefix = "leonida_qol_toolkit-0.4.0.dist-info/"
        entries = {"leonida_qol/__init__.py": (ROOT / "leonida_qol/__init__.py").read_bytes(),
                   prefix + "licenses/LICENSE": (ROOT / "LICENSE").read_bytes(),
                   prefix + "licenses/NOTICE.md": (ROOT / "NOTICE.md").read_bytes()}
        verify_wheel(entries)
        for name in ("leonida_qol/runner.dll", prefix + "ViceHook.dll", "leonida_qol.pth"):
            with self.assertRaises(ValueError):
                verify_wheel({**entries, name: b"fixture"})
        with self.assertRaises(ValueError):
            verify_wheel({key: data for key, data in entries.items() if not key.endswith("NOTICE.md")})

    def test_readme_footer_is_standardized_without_another_heading_or_broken_local_link(self):
        readme = (ROOT / "README.md").read_text()
        footer = "> **Legal:** Independently developed, unofficial mod for authorized offline single-player use only. Original project code is [MIT-licensed](LICENSE). ViceHook is a separately installed prerequisite; no game files, proprietary assets, loaders or circumvention tools are distributed. Rockstar Games and Take-Two retain their respective rights; no affiliation or endorsement. See [NOTICE.md](NOTICE.md) for third-party attribution."
        self.assertEqual(readme.count(footer), 1)
        for target in re.findall(r"\]\(([^)]+)\)", readme):
            if "://" not in target and not target.startswith("#"):
                self.assertTrue((ROOT / target.split("#", 1)[0]).is_file(), target)
        self.assertIn("offline", (ROOT / "docs/RELEASE_POLICY.md").read_text())
