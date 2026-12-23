"""Fail closed if private, generated, or unexpected paths enter the git index."""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT_FILES = {".gitignore", ".gitattributes", "README.md", "LICENSE", "pyproject.toml"}
ROOT_DIRS = {".githooks", ".github", "docs", "game", "leonida_qol", "scripts", "tests"}
FORBIDDEN_SUFFIXES = {".zip", ".sqlite3", ".log", ".pyc", ".pyo"}
SOURCE_SUFFIXES = {".py", ".md", ".json", ".toml", ".typed", ".lua", ".cpp", ".hpp"}


def validate_paths(paths: list[str]) -> None:
    for name in paths:
        path = pathlib.PurePosixPath(name)
        parts = path.parts
        if not parts or path.is_absolute() or ".." in parts:
            raise ValueError(f"Unsafe public path: {name}")
        if any(p.casefold() in {".development", ".git", "__pycache__", ".venv"} for p in parts):
            raise ValueError(f"Private/generated path: {name}")
        if path.suffix.casefold() in FORBIDDEN_SUFFIXES or path.name.startswith(".env"):
            raise ValueError(f"Private/generated file: {name}")
        if len(parts) == 1 and name not in ROOT_FILES:
            raise ValueError(f"Unreviewed public root file: {name}")
        if len(parts) > 1 and parts[0] not in ROOT_DIRS:
            raise ValueError(f"Unreviewed public directory: {name}")
        if len(parts) > 1 and parts[0] not in {".githooks", ".github", "game"} and path.suffix not in SOURCE_SUFFIXES:
            raise ValueError(f"Unreviewed public file type: {name}")
        if parts[0] == ".githooks" and name != ".githooks/pre-commit":
            raise ValueError(f"Unreviewed hook: {name}")
        if parts[0] == ".github" and name != ".github/workflows/ci.yml":
            raise ValueError(f"Unreviewed GitHub automation: {name}")
        if parts[0] == "game":
            lua = parts[:3] == ("game", "vicehook", "leonida_qol") and len(parts)==4 and path.name in {"main.lua","config.lua","bindings.lua","parking.lua","manifest.ini"}
            native = parts[:2] == ("game", "native") and len(parts)==3 and path.name in {"main.cpp","sdk_bridge.hpp","toolkit.hpp","ViceHook.def"}
            if not (lua or native):
                raise ValueError(f"Unreviewed game adapter file: {name}")


def main() -> int:
    result = subprocess.run(["git", "ls-files", "--stage", "-z"], check=True, stdout=subprocess.PIPE)
    try:
        entries = [p.split("\t", 1) for p in result.stdout.decode().split("\0") if p]
        validate_paths([entry[1] for entry in entries])
        for metadata, name in entries:
            if metadata.split()[0] not in {"100644", "100755"}:
                raise ValueError(f"Non-regular public file: {name}")
            if name.endswith(".md"):
                content = subprocess.check_output(["git", "show", f":{name}"])
                if b"PRIVATE DEVELOPMENT DOCUMENT" in content:
                    raise ValueError(f"Private document content: {name}")
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("Public index check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
