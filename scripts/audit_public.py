"""Audit public Git objects for private paths, credentials, data and license drift.

Only category/path diagnostics are printed. Matching secret bytes are never logged.
This bounded pattern audit is defense in depth, not a proof of secret absence.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

from check_public import validate_paths, validate_svg

PATTERNS = {
    "private_document": rb"PRIVATE DEVELOPMENT DOCUMENT",
    "library_identity": rb"libfile_[A-Za-z0-9_-]{24,}",
    "private_key": rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    "github_token": rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b",
    "cloud_access_key": rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "slack_token": rb"\bxox[baprs]-[A-Za-z0-9-]{20,}\b",
    "credential_url": rb"https?://[^\s/:]+:[^\s/@]+@",
    "sqlite_database": rb"\ASQLite format 3\x00",
}


def audit_content(path: str, content: bytes) -> None:
    if len(content) > 1_048_576:
        raise ValueError(f"Oversized public source: {path}")
    try:
        content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Non-text public source: {path}") from exc
    for category, pattern in PATTERNS.items():
        # Fixture code and the guard itself mention the private marker as a literal.
        if category == "private_document" and not path.endswith(".md"):
            continue
        if re.search(pattern, content):
            raise ValueError(f"Public audit category {category}: {path}")
    if path.endswith(".svg"):
        validate_svg(path, content)


def git(root: pathlib.Path, *arguments: str) -> bytes:
    return subprocess.check_output(["git", *arguments], cwd=root)


def audit_repository(root: pathlib.Path, *, history: bool = False, staged: bool = False) -> dict[str, int]:
    if history and staged:
        raise ValueError("Choose history or staged audit.")
    references = git(root, "rev-list", "--all").decode().splitlines() if history else ["HEAD"]
    seen: set[tuple[str, str]] = set()
    files = 0
    for reference in references:
        if staged:
            entries = git(root, "ls-files", "--stage", "-z").decode().split("\0")
        else:
            entries = git(root, "ls-tree", "-r", "-z", reference).decode().split("\0")
        parsed = [entry.split("\t", 1) for entry in entries if entry]
        validate_paths([name for _, name in parsed])
        for metadata, name in parsed:
            mode, _, blob = metadata.split() if not staged else (metadata.split()[0], "blob", metadata.split()[1])
            if mode not in {"100644", "100755"}:
                raise ValueError(f"Non-regular public source: {name}")
            key = (blob, pathlib.PurePosixPath(name).suffix if name.endswith((".md", ".svg")) else "")
            if key not in seen:
                audit_content(name, git(root, "cat-file", "blob", blob))
                seen.add(key)
            files += 1
    license_bytes = git(root, "show", ":LICENSE" if staged else "HEAD:LICENSE")
    if not license_bytes.startswith(b"MIT License\n") or b"Permission is hereby granted, free of charge" not in license_bytes:
        raise ValueError("Public source must retain its original MIT license.")
    if history:
        initial = git(root, "rev-list", "--max-parents=0", "HEAD").decode().strip()
        if ".development/" not in git(root, "show", f"{initial}:.gitignore").decode().splitlines():
            raise ValueError("Private development ignore rule missing from first commit.")
    return {"commits": len(references), "file_versions": files, "unique_blobs": len({blob for blob, _ in seen})}


def audit_attribution(root: pathlib.Path, *, staged: bool = False) -> int:
    """Handle-only publication audit; diagnostic messages omit names/addresses."""
    rows = git(root, "log", "--all", "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce").decode().splitlines()
    for row in rows:
        sha, author, author_email, committer, committer_email = row.split("\x1f")
        allowed = r"(?:[0-9]+\+)?ImPanick@users\.noreply\.github\.com"
        if author != "ImPanick" or committer != "ImPanick" or not re.fullmatch(allowed, author_email) or not re.fullmatch(allowed, committer_email):
            raise ValueError(f"Unexpected public attribution at commit {sha}; identity values redacted")
        if b"Copyright (c) 2026 ImPanick\n" not in git(root, "show", sha + ":LICENSE"):
            raise ValueError(f"Unexpected MIT attribution at commit {sha}; identity values redacted")
    if staged and b"Copyright (c) 2026 ImPanick\n" not in git(root, "show", ":LICENSE"):
        raise ValueError("MIT attribution must use the public handle.")
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--attribution", action="store_true")
    args = parser.parse_args()
    try:
        result = audit_repository(pathlib.Path.cwd(), history=args.history, staged=args.staged)
        if args.attribution:
            result["attribution_commits"] = audit_attribution(pathlib.Path.cwd(), staged=args.staged)
    except (ValueError, subprocess.CalledProcessError) as exc:
        print(f"Public audit refused: {exc}", file=sys.stderr)
        return 1
    print("Public audit passed: " + ", ".join(f"{key}={value}" for key, value in result.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
