"""Fail closed if private, generated, or unexpected paths enter the git index."""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT_FILES = {".gitignore", ".gitattributes", "README.md", "LICENSE", "NOTICE.md", "pyproject.toml"}
ROOT_DIRS = {".githooks", ".github", "assets", "docs", "game", "leonida_qol", "scripts", "tests"}
ASSETS = {"assets/banner.svg", "assets/status-experimental.svg", "assets/status-ci.svg", "assets/status-compatibility.svg", "assets/status-hook.svg"}
FORBIDDEN_SUFFIXES = {".zip", ".sqlite3", ".log", ".pyc", ".pyo"}
SOURCE_SUFFIXES = {".py", ".md", ".json", ".toml", ".typed", ".lua", ".cpp", ".hpp"}
LEGAL_TEXTS = {"docs/licenses/" + name for name in ("CC-BY-4.0.txt", "GCC-RUNTIME-EXCEPTION-3.1.txt", "GPL-3.0.txt", "MINGW-W64-NOTICES.txt", "WINPTHREADS-NOTICES.txt", "VICEHOOK-SDK-MIT.txt")}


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
        if len(parts) > 1 and parts[0] not in {".githooks", ".github", "assets", "game"} and path.suffix not in SOURCE_SUFFIXES and name not in LEGAL_TEXTS:
            raise ValueError(f"Unreviewed public file type: {name}")
        if parts[0] == ".githooks" and name != ".githooks/pre-commit":
            raise ValueError(f"Unreviewed hook: {name}")
        if parts[0] == ".github" and name != ".github/workflows/ci.yml":
            raise ValueError(f"Unreviewed GitHub automation: {name}")
        if parts[0] == "assets" and name not in ASSETS:
            raise ValueError(f"Unreviewed artwork: {name}")
        if parts[0] == "game":
            lua = parts[:3] == ("game", "vicehook", "leonida_qol") and len(parts)==4 and path.name in {"main.lua","config.lua","bindings.lua","parking.lua","session.lua","manifest.ini"}
            native = parts[:2] == ("game", "native") and len(parts)==3 and path.name in {"main.cpp","sdk_bridge.hpp","toolkit.hpp","ViceHook.def"}
            if not (lua or native):
                raise ValueError(f"Unreviewed game adapter file: {name}")


def validate_svg(name: str, content: bytes) -> None:
    """Keep this small reviewed artwork set self-contained; not a general SVG sanitizer."""
    if len(content) > 65_536 or re.search(rb"<!DOCTYPE|<!ENTITY", content, re.I) or b"PRIVATE DEVELOPMENT DOCUMENT" in content:
        raise ValueError(f"Unsupported artwork source: {name}")
    try:
        root = ET.fromstring(content.decode("utf-8"))
    except (UnicodeDecodeError, ET.ParseError) as exc:
        raise ValueError(f"Invalid SVG: {name}") from exc
    tags = {"svg", "title", "desc", "defs", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "tspan", "linearGradient", "radialGradient", "stop", "clipPath"}
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError(f"Expected SVG artwork: {name}")
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] not in tags:
            raise ValueError(f"Unsupported SVG element: {name}")
        for key, value in node.attrib.items():
            key = key.rsplit("}", 1)[-1].lower()
            if key.startswith("on") or key == "style" or "\\" in value or (key == "href" and not value.startswith("#")):
                raise ValueError(f"Active or external SVG content: {name}")
            for reference in re.findall(r"url\s*\(([^)]*)\)", value, re.I):
                if not reference.strip(" '\"").startswith("#"):
                    raise ValueError(f"External SVG resource: {name}")
            if re.search(r"(?:https?|data|javascript|file):|@import", value, re.I):
                raise ValueError(f"External SVG resource: {name}")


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
            if name.endswith(".svg"):
                validate_svg(name, subprocess.check_output(["git", "show", f":{name}"]))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("Public index check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
