"""Fail closed if private, generated, or unexpected paths enter the git index."""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT_FILES = {".gitignore", ".gitattributes", "README.md", "LICENSE", "pyproject.toml"}
ROOT_DIRS = {".githooks", "docs", "leonida_qol", "scripts", "tests"}
FORBIDDEN_SUFFIXES = {".zip", ".sqlite3", ".log", ".pyc", ".pyo"}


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


def main() -> int:
    result = subprocess.run(["git", "ls-files", "-z"], check=True, stdout=subprocess.PIPE)
    try:
        validate_paths([p for p in result.stdout.decode().split("\0") if p])
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("Public index check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
