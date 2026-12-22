"""Portable outfit snapshot serialization; no game save data or assets."""
from __future__ import annotations

from dataclasses import asdict

from .errors import ToolkitError
from .models import Identity, OutfitSnapshot, WorldStamp
from .storage import parse_preset


def snapshot_dict(snapshot: OutfitSnapshot) -> dict[str, object]:
    if not isinstance(snapshot, OutfitSnapshot):
        raise ToolkitError("snapshot_schema", "A typed outfit snapshot is required.")
    value = asdict(snapshot)
    value["outfit"]["pieces"] = [asdict(piece) for piece in snapshot.outfit.pieces]
    return value


def parse_snapshot(value: object) -> OutfitSnapshot:
    expected = {"name", "identity", "world", "outfit", "context_revision", "schema_version"}
    if not isinstance(value, dict) or set(value) != expected:
        raise ToolkitError("snapshot_schema", "Snapshot fields do not match schema 1.")
    if not isinstance(value["identity"], dict) or not isinstance(value["world"], dict):
        raise ToolkitError("snapshot_schema", "Snapshot identity/world must be objects.")
    try:
        preset = parse_preset({"name": value["name"], "outfit": value["outfit"]})
        return OutfitSnapshot(preset.name, Identity(**value["identity"]), WorldStamp(**value["world"]), preset.outfit,
                              value["context_revision"], value["schema_version"])
    except (TypeError, ValueError) as exc:
        if isinstance(exc, ToolkitError):
            raise
        raise ToolkitError("snapshot_schema", "Invalid outfit snapshot values.") from exc
