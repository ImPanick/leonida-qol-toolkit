"""Export a committed public source ZIP; refuse private/dirty/unexpected inputs."""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import zipfile

from check_public import validate_paths, validate_svg
from distribution_policy import verify_source

ROOT = Path(__file__).resolve().parents[1]


def git(*arguments: str) -> bytes:
    return subprocess.check_output(["git", *arguments], cwd=ROOT)


def build(output: Path) -> str:
    output = output.absolute()
    if output.exists() or output.is_symlink() or output.suffix != ".zip":
        raise ValueError("Choose a fresh .zip output path.")
    if output.parent.resolve().is_relative_to(ROOT):
        raise ValueError("Public archives must be written outside the source tree.")
    if git("status", "--porcelain", "--untracked-files=all").strip():
        raise ValueError("Commit all public changes before exporting.")
    paths = [p for p in git("ls-tree", "-r", "--name-only", "-z", "HEAD").decode().split("\0") if p]
    validate_paths(paths)
    source = git("archive", "--format=tar", "HEAD")
    files: dict[str, tuple[bytes, int]] = {}
    with tarfile.open(fileobj=io.BytesIO(source), mode="r:") as archive:
        for member in archive:
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError(f"Non-regular source member: {member.name}")
            handle = archive.extractfile(member)
            if handle is None:
                raise ValueError(f"Unreadable source member: {member.name}")
            content = handle.read()
            if member.name.endswith(".md") and b"PRIVATE DEVELOPMENT DOCUMENT" in content:
                raise ValueError(f"Private document content: {member.name}")
            if member.name.endswith(".svg"):
                validate_svg(member.name, content)
            files[member.name] = (content, member.mode)
    if set(files) != set(paths):
        raise ValueError("Archive membership differs from reviewed public tree.")
    verify_source({name: content for name, (content, _) in files.items()})
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as result:
        for name, (content, mode) in sorted(files.items()):
            info = zipfile.ZipInfo(f"leonida-qol-toolkit/{name}", date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = (0o100000 | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            result.writestr(info, content)
    return hashlib.sha256(output.read_bytes()).hexdigest()


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--output", type=Path, required=True)
    parsed = args.parse_args()
    try:
        checksum = build(parsed.output)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        args.exit(2, f"Source export refused: {exc}\n")
    print(f"{checksum}  {parsed.output.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
