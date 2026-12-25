"""Build the original x64 ViceHook plugin from pinned public SDK headers, without a game or SDK binary."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen

if __package__:
    from .distribution_policy import inspect_pe, native_notices, native_manifest, verify_native, SDK_EXPORTS
else:
    from distribution_policy import inspect_pe, native_notices, native_manifest, verify_native, SDK_EXPORTS

ROOT = Path(__file__).resolve().parents[1]
SDK_VERSION = "0.31.0"
SDK_COMMIT = "d6e64257c222e4eeddc9bcbf4688bb62fdeec48a"
# Canonical UTF-8/LF source, one final newline. No upstream source is vendored.
HEADERS = {
    "main.h": "6e00c10bd862ae10965832c3d842869d4739ebb143b0c499338cfcc6ddf1c775",
    "nativecaller.h": "e58040f98946d93a1909ef73e5805b2b33178f2a2e721e7b3b38e311a0c7bfb0",
    "natives.h": "a8a3e56e839cee15e52328c093c0ff33c1e184120f523d820f0f514508581a4b",
    "types.h": "8dbdc6246b6fcf915d14b4ee8a594446334e0af10db2c6ab745bb3bd8abc97fe",
}
SDK_LICENSE_SHA256 = "60427ca4ff6796cbc6cb620ceeca02187f6f4e9db3e92bda7119c59fe9a84201"


def canonical(data: bytes) -> bytes:
    data.decode("utf-8")
    return data.replace(b"\r\n", b"\n").rstrip() + b"\n"


def prepare_sdk(directory: Path, *, fetch: bool) -> None:
    directory = directory.absolute()
    if directory.is_symlink():
        raise ValueError("SDK cache must be a real directory.")
    directory.mkdir(parents=True, exist_ok=True)
    for name, expected in {**HEADERS, "LICENSE": SDK_LICENSE_SHA256}.items():
        path = directory / name
        if path.is_symlink():
            raise ValueError("SDK header symlink refused.")
        if not path.exists():
            if not fetch:
                raise ValueError("Missing pinned SDK header; use --fetch-sdk or supply the exact SDK.")
            relative = "LICENSE" if name == "LICENSE" else "sdk/inc/" + name
            url = f"https://raw.githubusercontent.com/0x000NULL/vicehook/{SDK_COMMIT}/{relative}"
            with urlopen(url, timeout=30) as response:
                data = response.read(2_000_001)
            if len(data) > 2_000_000:
                raise ValueError("SDK header too large.")
            data = canonical(data)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("Pinned SDK source mismatch.")
            with path.open("xb") as stream:
                stream.write(data)
        if not path.is_file() or path.stat().st_size > 2_000_000 or hashlib.sha256(canonical(path.read_bytes())).hexdigest() != expected:
            raise ValueError("Pinned SDK source mismatch; existing file preserved.")
    # Check the independently authored native binding table against the actual SDK.
    native_header = (directory / "natives.h").read_text()
    bridge = (ROOT / "game/native/sdk_bridge.hpp").read_text()
    bindings = re.findall(r'\{"([A-Z_]+)::([A-Z_]+)",0x([0-9A-F]+)ULL\}', bridge)
    if len(bindings) != 13:
        raise ValueError("Review the complete native binding table before building.")
    for namespace, name, identifier in bindings:
        section = re.search(r"namespace " + namespace + r"\s*\{([\s\S]*?)\n\}", native_header)
        match = re.search(r"\b" + name + r"\([^\n]*?0x([0-9A-Fa-f]+)ull", section[1]) if section else None
        if match is None or int(match[1], 16) != int(identifier, 16):
            raise ValueError("Documented native binding differs from the pinned SDK.")


def check_pe(data: bytes) -> None:
    inspect_pe(data)


def build(sdk: Path, output: Path, *, fetch: bool = False) -> dict[str, object]:
    output = output.absolute()
    if output.name != "LeonidaQoL.asi" or output.parent.exists() or output.parent.is_symlink() or output.parent.resolve().is_relative_to(ROOT):
        raise ValueError("Choose LeonidaQoL.asi in a new package directory outside the repository.")
    commands = {name: shutil.which("x86_64-w64-mingw32-" + name) for name in ("g++", "dlltool", "objdump")}
    if not all(commands.values()):
        raise RuntimeError("MinGW-w64 x64 C++ compiler/binutils required (Ubuntu: g++-mingw-w64-x86-64-posix).")
    prepare_sdk(sdk, fetch=fetch)
    compiler_version = subprocess.check_output([commands["g++"], "--version"], text=True, timeout=15).splitlines()[0]
    declared = set(re.findall(r"^    (\w+)$", (ROOT / "game/native/ViceHook.def").read_text(), re.M))
    if declared != SDK_EXPORTS:
        raise ValueError("Review the exact SDK import definitions before building.")
    with TemporaryDirectory(prefix="leonida-native-build-") as temporary:
        work = Path(temporary)
        library = work / "vicehook-import.a"
        subprocess.run([commands["dlltool"], "--dllname", "ViceHook.dll", "--input-def", str(ROOT / "game/native/ViceHook.def"),
                        "--output-lib", str(library)], check=True, timeout=60)
        binary = work / "LeonidaQoL.asi"
        subprocess.run([commands["g++"], "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static",
                        "-static-libgcc", "-static-libstdc++", "-isystem", str(sdk.absolute()),
                        "-Wl,--no-insert-timestamp", "-Wl,--no-undefined", "-Wl,--exclude-all-symbols",
                        str(ROOT / "game/native/main.cpp"), str(library), "-o", str(binary)], check=True, timeout=180)
        data = binary.read_bytes()
        check_pe(data)
        parsed_imports = inspect_pe(data)
        imports = subprocess.check_output([commands["objdump"], "-p", str(binary)], text=True, timeout=30)
        libraries = re.findall(r"DLL Name:\s*(\S+)", imports)
        if {name.lower() for name in libraries} != set(parsed_imports):
            raise ValueError("Independent PE import inspections differ.")
        license_data = canonical((sdk / "LICENSE").read_bytes())
        entries = {"LeonidaQoL.asi": data, **native_notices(license_data)}
        entries["package-manifest.json"] = native_manifest(entries)
        verify_native(entries)
        staging = work / "package";staging.mkdir()
        for name, content in entries.items():
            (staging / name).write_bytes(content)
        output.parent.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(staging, output.parent)
    return {"output": str(output), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
            "sdk": SDK_VERSION, "sdk_commit": SDK_COMMIT, "architecture": "windows-x64", "imports": libraries,
            "import_symbols": parsed_imports, "package_files": sorted(entries),
            "compiler": compiler_version,
            "sdk_license": str(output.with_suffix(".SDK-LICENSE.txt")), "live_game_verified": False,
            "authorization_binding": "unavailable_in_pinned_sdk; gameplay gated"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-dir", type=Path, required=True)
    parser.add_argument("--fetch-sdk", action="store_true", help="Fetch four verified public SDK headers and MIT notice at the pinned commit")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.sdk_dir, args.output, fetch=args.fetch_sdk), indent=2))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Native build refused: {exc}\n")
