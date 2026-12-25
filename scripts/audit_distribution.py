"""Audit exact source/Lua/wheel/native package contents without executing binaries."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__:
    from .distribution_policy import native_directory, verify_native, verify_lua, verify_source, verify_wheel, zip_entries
else:
    from distribution_policy import native_directory, verify_native, verify_lua, verify_source, verify_wheel, zip_entries


def audit(kind: str, path: Path) -> dict:
    entries = native_directory(path) if kind == "native-dir" else zip_entries(path)
    if kind in {"native-dir", "native-zip"}:
        manifest = verify_native(entries)
        return {"kind": kind, "files": len(entries), "manifest": manifest}
    if kind == "lua-zip":
        verify_lua(entries)
    elif kind == "wheel":
        verify_wheel(entries)
    elif kind == "source-zip":
        prefix = "leonida-qol-toolkit/"
        if not all(name.startswith(prefix) for name in entries):
            raise ValueError("Unexpected public source root.")
        verify_source({name[len(prefix):]: data for name, data in entries.items()})
    else:
        raise ValueError("Unknown package kind.")
    return {"kind": kind, "files": len(entries), "verified": True, "live_game_verified": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("native-dir", "native-zip", "lua-zip", "source-zip", "wheel"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.kind, args.path), indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Distribution audit refused: {exc}\n")
