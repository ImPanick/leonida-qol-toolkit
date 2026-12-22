"""Strict JSON for configuration and sidecar imports."""
from __future__ import annotations

import json

from .errors import ToolkitError


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ToolkitError("json_duplicate", f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _constant(value: str) -> None:
    raise ToolkitError("json_constant", f"Non-finite JSON number is not accepted: {value}")


def decode(text: str, *, maximum_bytes: int = 2_097_152) -> object:
    if not isinstance(text, str) or len(text.encode("utf-8")) > maximum_bytes:
        raise ToolkitError("json_size", "JSON input exceeds its size limit.")
    try:
        return json.loads(text, object_pairs_hook=_object, parse_constant=_constant)
    except (json.JSONDecodeError, RecursionError, UnicodeError) as exc:
        raise ToolkitError("json_syntax", f"Invalid JSON: {exc}") from exc
