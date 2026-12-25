"""Build only this original Lua add-on; no hook, SDK, game files or native binaries."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import zipfile

if __package__:
    from .distribution_policy import LUA_FILES, verify_lua
else:
    from distribution_policy import LUA_FILES, verify_lua

ROOT = Path(__file__).resolve().parents[1]
FILES = LUA_FILES


def package(output: Path) -> str:
    output = output.absolute()
    if output.exists() or output.is_symlink() or output.suffix != ".zip" or output.parent.resolve().is_relative_to(ROOT):
        raise ValueError("Choose a fresh ZIP outside the repository.")
    entries = {f"scripts/leonida_qol/{name}": ROOT / "game/vicehook/leonida_qol" / name for name in FILES}
    entries["scripts/leonida_qol/LICENSE"] = ROOT / "LICENSE"
    entries["scripts/leonida_qol/NOTICE.md"] = ROOT / "NOTICE.md"
    entries["scripts/leonida_qol/CC-BY-4.0.txt"] = ROOT / "docs/licenses/CC-BY-4.0.txt"
    content = {}
    for name, path in entries.items():
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 131_072:
            raise ValueError("Unsafe adapter source member.")
        data = path.read_bytes()
        data.decode("utf-8")
        if b"PRIVATE DEVELOPMENT DOCUMENT" in data:
            raise ValueError("Private content in adapter source.")
        content[name] = data
    verify_lua(content)
    manifest = content["scripts/leonida_qol/manifest.ini"].decode()
    if "author = ImPanick\n" not in manifest or "min_vicehook = 0.16.0\n" not in manifest:
        raise ValueError("Adapter attribution/SDK pin changed.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(content.items()):
            info = zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return hashlib.sha256(output.read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        checksum = package(args.output)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Adapter package refused: {exc}\n")
    print(checksum + "  " + args.output.name)
