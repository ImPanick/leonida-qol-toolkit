"""Toolkit-owned local database paths. No native file discovery or access."""
from __future__ import annotations

import os
from pathlib import Path

from .errors import ToolkitError


def database_path(directory: Path, filename: str) -> tuple[Path, bool]:
    raw = directory.expanduser()
    if ".." in raw.parts:
        raise ToolkitError("storage_path", "Use a normalized data directory without parent traversal.")
    directory = raw.absolute()
    path = directory / filename
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ToolkitError("storage_symlink", "Database paths cannot traverse symbolic links.")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.exists():
        if not path.is_file() or path.stat().st_size > 16_777_216:
            raise ToolkitError("storage_size", "Database must be a regular toolkit file of at most 16 MiB.")
        return path, False
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        raise ToolkitError("storage_race", "Database was created concurrently; retry opening after initialization.") from None
    os.close(descriptor)
    return path, True
