"""Reviewed distribution contracts. Parses files only; never loads a plugin or runner."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LUA_FILES = ("bindings.lua", "config.lua", "main.lua", "parking.lua", "session.lua", "manifest.ini")
LICENSE_FILES = ("CC-BY-4.0.txt", "GCC-RUNTIME-EXCEPTION-3.1.txt", "GPL-3.0.txt", "MINGW-W64-NOTICES.txt", "WINPTHREADS-NOTICES.txt")
NATIVE_MEMBERS = frozenset({"LeonidaQoL.asi", "LICENSE", "NOTICE.md", "THIRD_PARTY.md", "LeonidaQoL.SDK-LICENSE.txt", "package-manifest.json", *LICENSE_FILES})
SYSTEM_DLLS = frozenset({"kernel32.dll", "msvcrt.dll", "user32.dll", "advapi32.dll"})
SDK_EXPORTS = frozenset({"scriptRegister", "scriptUnregister", "scriptWait", "unloadHandlerRegister", "menuPageAdd", "menuItemAdd", "menuItemSet", "eventSubscribe", "getHookVersion", "getGameVersion", "gameStoryKnown", "getHookFeature", "nativeExists", "nativeInit", "nativePush64", "nativeCall", "getFlowState", "autosaveRunning", "vehicleHandlingGet", "vehicleHandlingSet", "gameFieldGet", "entityOwnerGet", "entityOwnerSet", "logLine", "hudNotice"})


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inventory() -> dict:
    value = json.loads((ROOT / "scripts/license_inventory.json").read_text())
    if value.get("schema") != 1 or set(value.get("texts", {})) != {"docs/licenses/" + name for name in (*LICENSE_FILES, "VICEHOOK-SDK-MIT.txt")}:
        raise ValueError("Unreviewed license inventory.")
    for name, item in value["texts"].items():
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or sha256(path.read_bytes()) != item["sha256"]:
            raise ValueError("License inventory integrity mismatch: " + name)
    return value


def safe_names(names: list[str]) -> None:
    seen: set[str] = set()
    for name in names:
        path = PurePosixPath(name)
        if not name or "\\" in name or ":" in name or "\x00" in name or path.is_absolute() or ".." in path.parts or str(path) != name:
            raise ValueError("Unsafe distribution path.")
        if name.casefold() in seen:
            raise ValueError("Duplicate or case-colliding distribution member.")
        seen.add(name.casefold())


def zip_entries(path: Path) -> dict[str, bytes]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 40_000_000:
        raise ValueError("Unsafe distribution archive.")
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        if len(members) > 500 or sum(item.file_size for item in members) > 40_000_000:
            raise ValueError("Distribution archive exceeds reviewed bounds.")
        safe_names([item.filename for item in members])
        for item in members:
            mode = item.external_attr >> 16
            if item.is_dir() or stat.S_IFMT(mode) not in (0, stat.S_IFREG) or item.flag_bits & 1:
                raise ValueError("Non-regular or encrypted distribution member.")
        return {item.filename: archive.read(item) for item in members}


def inspect_pe(data: bytes) -> dict[str, list[str]]:
    """Bounded PE32+ import inspection. No execution, disassembly or game access."""
    def unpack(fmt: str, offset: int):
        if offset < 0 or offset + struct.calcsize(fmt) > len(data):
            raise ValueError("Truncated PE structure.")
        return struct.unpack_from(fmt, data, offset)
    if not 256 <= len(data) <= 16_000_000 or data[:2] != b"MZ":
        raise ValueError("Expected the original x64 ASI, not another binary.")
    offset = unpack("<I", 0x3C)[0]
    if data[offset:offset + 4] != b"PE\0\0":
        raise ValueError("Invalid PE signature.")
    machine, count = unpack("<HH", offset + 4)
    optional_size, flags = unpack("<HH", offset + 20)
    optional = offset + 24
    if machine != 0x8664 or not flags & 0x2000 or unpack("<H", optional)[0] != 0x20B or not 1 <= count <= 96 or optional_size < 128:
        raise ValueError("Expected an x64 PE32+ DLL.")
    if unpack("<I", optional + 108)[0] < 2:
        raise ValueError("PE import directory unavailable.")
    import_rva, import_size = unpack("<II", optional + 120)
    if not import_rva or not 20 <= import_size <= 65536:
        raise ValueError("Invalid PE import directory.")
    sections = []
    for index in range(count):
        base = optional + optional_size + index * 40
        virtual_size, address, raw_size, raw_offset = unpack("<IIII", base + 8)
        if raw_offset + raw_size > len(data):
            raise ValueError("PE section exceeds file.")
        sections.append((address, raw_size, raw_offset))
    def locate(rva: int, length: int) -> int:
        matches = [raw + rva - address for address, size, raw in sections if address <= rva and rva - address + length <= size]
        if len(matches) != 1:
            raise ValueError("Unbacked or overlapping PE import RVA.")
        return matches[0]
    def string(rva: int) -> str:
        out = bytearray()
        for index in range(512):
            value = data[locate(rva + index, 1)]
            if value == 0:
                try:
                    text = out.decode("ascii")
                except UnicodeDecodeError as exc:
                    raise ValueError("Invalid PE import name.") from exc
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.@$?-]*", text):
                    raise ValueError("Invalid PE import name.")
                return text
            out.append(value)
        raise ValueError("Unterminated PE import name.")
    imports: dict[str, list[str]] = {}
    for index in range(min(import_size // 20, 64)):
        original, stamp, chain, name_rva, thunk = unpack("<IIIII", locate(import_rva + index * 20, 20))
        if not any((original, stamp, chain, name_rva, thunk)):
            break
        name = string(name_rva).lower()
        if name in imports or name not in SYSTEM_DLLS | {"vicehook.dll"}:
            raise ValueError("Unreviewed external DLL import: " + name)
        symbols = []
        for n in range(1024):
            value = unpack("<Q", locate((original or thunk) + n * 8, 8))[0]
            if value == 0:
                break
            if value >> 63:
                raise ValueError("Ordinal PE imports require review.")
            symbols.append(string(value + 2))
        else:
            raise ValueError("Unterminated PE import table.")
        if name == "vicehook.dll" and (not symbols or set(symbols) - SDK_EXPORTS):
            raise ValueError("Unreviewed ViceHook export import.")
        imports[name] = symbols
    else:
        raise ValueError("Unterminated PE import descriptors.")
    if "vicehook.dll" not in imports:
        raise ValueError("External ViceHook prerequisite import missing.")
    return imports


def native_notices(sdk_license: bytes) -> dict[str, bytes]:
    approved = inventory()
    if sha256(sdk_license) != approved["native_sdk"]["sdk_license_sha256"]:
        raise ValueError("SDK MIT notice mismatch.")
    return {"LICENSE": (ROOT / "LICENSE").read_bytes(), "NOTICE.md": (ROOT / "NOTICE.md").read_bytes(),
            "THIRD_PARTY.md": (ROOT / "docs/third-party.md").read_bytes(), "LeonidaQoL.SDK-LICENSE.txt": sdk_license,
            **{name: (ROOT / "docs/licenses" / name).read_bytes() for name in LICENSE_FILES}}


def native_manifest(entries: dict[str, bytes]) -> bytes:
    approved = inventory()
    value = {"schema": 1, "project": "leonida-qol-toolkit", "architecture": "windows-x64", "sdk": approved["native_sdk"],
             "authorization_binding": "unavailable_in_pinned_sdk; gameplay gated", "live_game_verified": False,
             "imports": inspect_pe(entries["LeonidaQoL.asi"]),
             "files": {name: {"sha256": sha256(data), "bytes": len(data)} for name, data in sorted(entries.items()) if name != "package-manifest.json"}}
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def verify_native(entries: dict[str, bytes]) -> dict:
    safe_names(list(entries))
    if set(entries) != NATIVE_MEMBERS:
        raise ValueError("Native package differs from the reviewed exact allowlist.")
    for name, data in native_notices(entries["LeonidaQoL.SDK-LICENSE.txt"]).items():
        if entries[name] != data:
            raise ValueError("Missing, altered or unrelated native notice: " + name)
    expected = native_manifest(entries)
    if entries["package-manifest.json"] != expected:
        raise ValueError("Native package manifest does not match actual files/imports.")
    return json.loads(expected)


def native_directory(path: Path) -> dict[str, bytes]:
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Native staging directory must be real.")
    files = list(path.iterdir())
    if any(p.is_symlink() or not p.is_file() or p.stat().st_size > 16_000_000 for p in files):
        raise ValueError("Unexpected native staging entry.")
    return {p.name: p.read_bytes() for p in files}


def verify_lua(entries: dict[str, bytes]) -> None:
    safe_names(list(entries))
    prefix = "scripts/leonida_qol/"
    expected = {prefix + name: (ROOT / "game/vicehook/leonida_qol" / name).read_bytes() for name in LUA_FILES}
    expected.update({prefix + name: (ROOT / name).read_bytes() for name in ("LICENSE", "NOTICE.md")})
    expected[prefix + "CC-BY-4.0.txt"] = (ROOT / "docs/licenses/CC-BY-4.0.txt").read_bytes()
    inventory()
    if entries != expected:
        raise ValueError("Lua package differs from reviewed sources and applicable notices.")


def verify_source(entries: dict[str, bytes]) -> None:
    if __package__:
        from .check_public import validate_paths
    else:
        from check_public import validate_paths
    safe_names(list(entries));validate_paths(list(entries))
    if not {"LICENSE", "NOTICE.md"} <= entries.keys():
        raise ValueError("Source distribution requires original MIT and scoped NOTICE.")
    for name, data in entries.items():
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
            raise ValueError("Source distribution differs from reviewed checkout: " + name)
    if any(name.startswith("game/") for name in entries):
        inventory()
        if not {"docs/RELEASE_POLICY.md", "scripts/license_inventory.json", *("docs/licenses/" + name for name in (*LICENSE_FILES, "VICEHOOK-SDK-MIT.txt"))} <= entries.keys():
            raise ValueError("Source distribution missing permanent policy or applicable legal texts.")


def verify_wheel(entries: dict[str, bytes]) -> None:
    safe_names(list(entries))
    metadata = {name.split("/", 1)[0] for name in entries if re.match(r"leonida_qol_toolkit-[0-9.]+\.dist-info/", name)}
    if len(metadata) != 1:
        raise ValueError("Unexpected wheel metadata directory.")
    prefix = metadata.pop() + "/"
    allowed = {"METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD", "LICENSE", "NOTICE.md", "licenses/LICENSE", "licenses/NOTICE.md"}
    for name, data in entries.items():
        if name.startswith("leonida_qol/"):
            path = ROOT / name
            if path.is_symlink() or not path.is_file() or not (name.endswith(".py") or name == "leonida_qol/py.typed") or path.read_bytes() != data:
                raise ValueError("Unreviewed or altered wheel source member.")
        elif not name.startswith(prefix) or name[len(prefix):] not in allowed:
            raise ValueError("Unexpected wheel member.")
    for name in ("LICENSE", "NOTICE.md"):
        actual = [entries[key] for key in (prefix + name, prefix + "licenses/" + name) if key in entries]
        if len(actual) != 1 or actual[0] != (ROOT / name).read_bytes():
            raise ValueError("Wheel missing original MIT or scoped NOTICE.")
