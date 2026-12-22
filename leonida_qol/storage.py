"""Versioned, transactional toolkit sidecar presets. Never a native save editor."""
from __future__ import annotations

from dataclasses import asdict
import json
import os
from pathlib import Path
import sqlite3
from time import monotonic

from .errors import ToolkitError
from .jsonio import decode
from .models import Outfit, Piece, Preset
from .paths import database_path

MAX_PRESETS = 1_000


def preset_dict(preset: Preset) -> dict[str, object]:
    return asdict(preset)


def parse_preset(value: object) -> Preset:
    if not isinstance(value, dict) or set(value) != {"name", "outfit"}:
        raise ToolkitError("preset_schema", "A preset requires only name and outfit.")
    outfit = value["outfit"]
    if not isinstance(outfit, dict) or set(outfit) != {"model", "pieces"}:
        raise ToolkitError("preset_schema", "Outfit requires model and pieces.")
    pieces = outfit["pieces"]
    if not isinstance(pieces, list) or not 1 <= len(pieces) <= 16:
        raise ToolkitError("preset_schema", "Outfit needs between 1 and 16 pieces.")
    result: list[Piece] = []
    for piece in pieces:
        if not isinstance(piece, dict) or set(piece) != {"slot", "item"}:
            raise ToolkitError("preset_schema", "Each piece requires only slot and item.")
        result.append(Piece(piece["slot"], piece["item"]))
    return Preset(value["name"], Outfit(outfit["model"], tuple(result)))


class PresetStore:
    """One dedicated toolkit.sqlite3. Unknown schema/corruption is never reset."""

    def __init__(self, directory: Path, *, timeout: float = 1.0) -> None:
        self.directory = directory.expanduser().absolute()
        self.path = self.directory / "toolkit.sqlite3"
        self._connection: sqlite3.Connection | None = None
        try:
            self.path, created = database_path(self.directory, "toolkit.sqlite3")
            existed = not created
            connection = sqlite3.connect(self.path, timeout=timeout)
            self._connection = connection
            connection.execute("PRAGMA trusted_schema=OFF")
            connection.execute("PRAGMA synchronous=FULL")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if not existed:
                with connection:
                    connection.execute("BEGIN IMMEDIATE")
                    connection.execute("CREATE TABLE presets (name TEXT PRIMARY KEY, payload TEXT NOT NULL)")
                    connection.execute("PRAGMA user_version = 1")
                os.chmod(self.path, 0o600)
            elif version != 1:
                raise ToolkitError("storage_version", "Unsupported sidecar schema; preserve the file and restore an exported backup.")
            columns = tuple(row[1] for row in connection.execute("PRAGMA table_info(presets)"))
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if columns != ("name", "payload") or tables != {"presets"}:
                raise ToolkitError("storage_schema", "Sidecar schema does not match this toolkit.")
            if connection.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger','view') LIMIT 1").fetchone():
                raise ToolkitError("storage_schema", "Unexpected triggers/views in toolkit sidecar.")
            if connection.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ToolkitError("storage_corrupt", "Sidecar integrity check failed; file preserved.")
        except (OSError, sqlite3.Error, ToolkitError) as exc:
            self.close()
            if isinstance(exc, ToolkitError):
                raise
            raise ToolkitError("storage_open", f"Cannot open toolkit sidecar: {exc}") from exc

    @property
    def connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise ToolkitError("storage_closed", "Preset store is closed.")
        return self._connection

    def _write(self, presets: list[Preset], *, replace_existing: bool) -> None:
        if len(presets) > MAX_PRESETS or len({p.name for p in presets}) != len(presets):
            raise ToolkitError("preset_limit", "Imports must have unique names and at most 1,000 presets.")
        try:
            connection = self.connection
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                names = {row[0] for row in connection.execute("SELECT name FROM presets")}
                if len(names | {p.name for p in presets}) > MAX_PRESETS:
                    raise ToolkitError("preset_limit", "Sidecar is limited to 1,000 presets.")
                statement = "INSERT INTO presets(name,payload) VALUES (?,?)"
                if replace_existing:
                    statement += " ON CONFLICT(name) DO UPDATE SET payload=excluded.payload"
                for preset in presets:
                    connection.execute(statement, (preset.name, json.dumps(preset_dict(preset), ensure_ascii=False)))
        except sqlite3.IntegrityError as exc:
            raise ToolkitError("preset_exists", "Preset already exists; select replace explicitly.") from exc
        except sqlite3.Error as exc:
            raise ToolkitError("storage_write", f"Sidecar transaction failed: {exc}") from exc

    def put(self, preset: Preset, *, replace_existing: bool = False) -> None:
        if not isinstance(preset, Preset):
            raise ToolkitError("preset_schema", "A typed preset is required.")
        self._write([preset], replace_existing=replace_existing)

    def list(self) -> tuple[Preset, ...]:
        try:
            rows = self.connection.execute("SELECT name,payload FROM presets ORDER BY name LIMIT ?", (MAX_PRESETS + 1,)).fetchall()
            if len(rows) > MAX_PRESETS:
                raise ToolkitError("preset_limit", "Sidecar exceeds its supported size.")
            presets = tuple(parse_preset(decode(row[1], maximum_bytes=8_192)) for row in rows)
            if any(preset.name != row[0] for preset, row in zip(presets, rows)):
                raise ToolkitError("storage_corrupt", "Stored name and preset content do not match.")
            return presets
        except sqlite3.Error as exc:
            raise ToolkitError("storage_read", f"Cannot read sidecar: {exc}") from exc

    def get(self, name: str) -> Preset:
        try:
            row = self.connection.execute("SELECT name,payload FROM presets WHERE name=?", (name,)).fetchone()
            if row is None:
                raise ToolkitError("preset_missing", "No preset has this name.")
            preset = parse_preset(decode(row[1], maximum_bytes=8_192))
            if preset.name != row[0]:
                raise ToolkitError("storage_corrupt", "Stored name does not match payload.")
            return preset
        except sqlite3.Error as exc:
            raise ToolkitError("storage_read", f"Cannot read preset: {exc}") from exc

    def put_if_unchanged(self, preset: Preset, expected: Preset) -> None:
        if not isinstance(preset, Preset) or not isinstance(expected, Preset) or preset.name != expected.name:
            raise ToolkitError("preset_conflict", "Optimistic updates need matching typed preset names.")
        try:
            with self.connection:
                self.connection.execute("BEGIN IMMEDIATE")
                if self.get(expected.name) != expected:
                    raise ToolkitError("preset_conflict", "Preset changed since it was read.")
                self.connection.execute("UPDATE presets SET payload=? WHERE name=?", (json.dumps(preset_dict(preset), ensure_ascii=False), preset.name))
        except sqlite3.Error as exc:
            raise ToolkitError("storage_write", f"Optimistic preset update failed: {exc}") from exc

    def backup(self, directory: Path) -> Path:
        if self.connection.in_transaction:
            raise ToolkitError("backup_busy", "Finish the active toolkit transaction before creating a backup.")
        target, created = database_path(directory, "toolkit.sqlite3")
        if not created:
            raise ToolkitError("backup_exists", "Backup destination must be a fresh toolkit directory; existing data preserved.")
        try:
            destination = sqlite3.connect(target, timeout=1.0)
            deadline = monotonic() + 2.0
            def progress(status: int, remaining: int, total: int) -> None:
                if monotonic() > deadline:
                    raise ToolkitError("backup_busy", "Backup exceeded its two-second bounded operation window.")
            try:
                self.connection.backup(destination, pages=64, progress=progress, sleep=0.01)
                if destination.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    raise ToolkitError("backup_integrity", "New backup failed its integrity check.")
            finally:
                destination.close()
            return target
        except (sqlite3.Error, ToolkitError) as exc:
            target.unlink(missing_ok=True)
            if isinstance(exc, ToolkitError):
                raise
            raise ToolkitError("backup_failed", f"Database backup failed: {exc}") from exc

    def delete(self, name: str) -> None:
        try:
            with self.connection:
                cursor = self.connection.execute("DELETE FROM presets WHERE name=?", (name,))
                if cursor.rowcount != 1:
                    raise ToolkitError("preset_missing", "No preset has this name.")
        except sqlite3.Error as exc:
            raise ToolkitError("storage_write", f"Cannot delete preset: {exc}") from exc

    def export_json(self) -> str:
        return json.dumps({"schema_version": 1, "presets": [preset_dict(p) for p in self.list()]},
                          ensure_ascii=False, indent=2) + "\n"

    def import_json(self, text: str, *, replace_existing: bool = False) -> int:
        value = decode(text)
        if not isinstance(value, dict) or set(value) != {"schema_version", "presets"}:
            raise ToolkitError("import_schema", "Import requires schema_version and presets.")
        if type(value["schema_version"]) is not int or value["schema_version"] != 1:
            raise ToolkitError("import_version", "Only preset schema_version 1 is supported.")
        if not isinstance(value["presets"], list) or len(value["presets"]) > MAX_PRESETS:
            raise ToolkitError("import_schema", "Import must contain at most 1,000 presets.")
        presets = [parse_preset(p) for p in value["presets"]]
        self._write(presets, replace_existing=replace_existing)
        return len(presets)

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def __enter__(self) -> PresetStore:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
