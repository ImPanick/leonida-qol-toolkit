"""Offline package/source/lifecycle verification used locally and by GitHub Actions.

Build tools must already be installed. No network or game runtime is used.
The work directory must be new and outside the repository.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

from distribution_policy import verify_wheel, verify_lua, zip_entries

ROOT = Path(__file__).resolve().parents[1]


def run(*arguments: str, cwd: Path) -> str:
    result = subprocess.run(arguments, cwd=cwd, env=dict(os.environ, PIP_NO_INDEX="1", PYTHONDONTWRITEBYTECODE="1"),
                            capture_output=True, text=True, timeout=120)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"Verification command failed: {arguments[0]} (exit {result.returncode})")
    return result.stdout


def build_wheel(source: Path, destination: Path, *, current: bool = True) -> Path:
    destination.mkdir()
    run(sys.executable, "-m", "pip", "wheel", "--no-index", "--no-build-isolation", "--no-deps", "--no-cache-dir",
        "--wheel-dir", str(destination), str(source), cwd=destination.parent)
    wheels = list(destination.glob("*.whl"))
    if len(wheels) != 1:
        raise RuntimeError("Expected exactly one wheel.")
    with zipfile.ZipFile(wheels[0]) as archive:
        for name in archive.namelist():
            if any(part in {".development", ".git", "tests", "__pycache__"} for part in Path(name).parts):
                raise RuntimeError("Private/generated path in wheel.")
            if not name.startswith(("leonida_qol/", "leonida_qol_toolkit-")) or name.endswith((".sqlite3", ".zip", ".log")):
                raise RuntimeError("Unexpected wheel content.")
    if current:
        verify_wheel(zip_entries(wheels[0]))
    return wheels[0]


def extract_baseline(reference: str, destination: Path) -> Path:
    source = subprocess.check_output(["git", "archive", "--format=tar", reference], cwd=ROOT)
    destination.mkdir()
    with tarfile.open(fileobj=io.BytesIO(source)) as archive:
        for member in archive:
            if member.isdir():
                continue
            if not member.isfile() or Path(member.name).is_absolute() or ".." in Path(member.name).parts or ".development" in Path(member.name).parts:
                raise RuntimeError("Unsafe baseline source member.")
            target = destination / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            content = archive.extractfile(member)
            if content is None:
                raise RuntimeError("Unreadable baseline source member.")
            target.write_bytes(content.read())
            target.chmod(member.mode)
    return destination


def verify(work: Path, baseline_ref: str | None) -> dict[str, object]:
    work = work.absolute()
    if work.exists() or work.parent.resolve().is_relative_to(ROOT):
        raise ValueError("Choose a new work directory outside the source tree.")
    work.mkdir(parents=True)
    current = build_wheel(ROOT, work / "current-wheel")
    baseline = None
    if baseline_ref is not None:
        old_source = extract_baseline(baseline_ref, work / "baseline-source")
        baseline = build_wheel(old_source, work / "baseline-wheel", current=False)
    environment = work / "venv"
    run(sys.executable, "-m", "venv", "--system-site-packages", str(environment), cwd=work)
    binary = environment / ("Scripts" if os.name == "nt" else "bin")
    python = str(binary / ("python.exe" if os.name == "nt" else "python"))
    cli = str(binary / ("leonida-qol.exe" if os.name == "nt" else "leonida-qol"))
    install = (python, "-m", "pip", "install", "--no-index", "--no-deps", "--no-cache-dir")
    run(*install, str(baseline if baseline is not None else current), cwd=work)
    data = work / "user-data"
    config = work / "user-settings.json"
    config.write_text('{"schema_version":1,"features":{"atm":true},"relationship_bps":7500}\n')
    config_bytes = config.read_bytes()
    run(cli, "--data-dir", str(data), "presets", "put", "--file", str(ROOT / "docs/preset-example.json"), cwd=work)
    before = run(cli, "--data-dir", str(data), "presets", "export", cwd=work)
    db_hash = hashlib.sha256((data / "toolkit.sqlite3").read_bytes()).hexdigest()
    run(*install, "--upgrade", "--force-reinstall", str(current), cwd=work)
    assert run(cli, "--data-dir", str(data), "presets", "export", cwd=work) == before
    assert config.read_bytes() == config_bytes
    assert hashlib.sha256((data / "toolkit.sqlite3").read_bytes()).hexdigest() == db_hash
    status = json.loads(run(cli, "--config", str(config), "status", cwd=work))
    assert status["configuration"]["features"]["atm"] and not status["configuration"]["features"]["handling"]
    demo = json.loads(run(cli, "demo", cwd=work))
    assert demo["evidence"] == "synthetic_only" and demo["native_verified"] is False
    assert demo["handling"]["baseline_restored"] and demo["durable_intents"]["unknown_outcome_blocks_after_restart"]
    run(python, "-c", "from pathlib import Path; import leonida_qol,sys; assert Path(leonida_qol.__file__).is_relative_to(sys.prefix)", cwd=work)
    run(python, "-m", "pip", "uninstall", "-y", "leonida-qol-toolkit", cwd=work)
    run(python, "-c", "import importlib.util; assert importlib.util.find_spec('leonida_qol') is None", cwd=work)
    assert config.read_bytes() == config_bytes
    assert hashlib.sha256((data / "toolkit.sqlite3").read_bytes()).hexdigest() == db_hash
    source_zip = work / "public-source.zip"
    run(sys.executable, str(ROOT / "scripts/build_source.py"), "--output", str(source_zip), cwd=ROOT)
    with zipfile.ZipFile(source_zip) as archive:
        for member in archive.infolist():
            parts = Path(member.filename).parts
            if not parts or parts[0] != "leonida-qol-toolkit" or ".." in parts or ".development" in parts:
                raise RuntimeError("Unsafe public source archive.")
            target = work / "extracted" / member.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
            target.chmod((member.external_attr >> 16) & 0o777)
    extracted = work / "extracted/leonida-qol-toolkit"
    run(sys.executable, "-m", "unittest", "discover", "-q", cwd=extracted)
    extracted_demo = json.loads(run(sys.executable, "-m", "leonida_qol", "demo", cwd=extracted))
    assert extracted_demo["native_verified"] is False
    game_zip = work / "vicehook-addon.zip"
    run(sys.executable, "scripts/package_vicehook.py", "--output", str(game_zip), cwd=extracted)
    with zipfile.ZipFile(game_zip) as archive:
        expected = {"scripts/leonida_qol/" + name for name in
                    ("main.lua", "config.lua", "bindings.lua", "parking.lua", "session.lua", "manifest.ini", "LICENSE", "NOTICE.md", "CC-BY-4.0.txt")}
        if set(archive.namelist()) != expected:
            raise RuntimeError("Unexpected game add-on distribution member.")
        for name in sorted(expected):
            target = work / "game-extracted" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
    verify_lua(zip_entries(game_zip))
    run(sys.executable, "scripts/test_vicehook.py", "--mod-root",
        str(work / "game-extracted/scripts/leonida_qol"), cwd=extracted)
    return {"success": True, "wheel": current.name, "baseline_upgrade_checked": baseline is not None,
            "data_preserved": True, "installed_cli_checked": True, "uninstall_checked": True,
            "clean_extract_tests_checked": True, "game_package_entry_point_checked": True,
            "native_verified": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--baseline-ref")
    args = parser.parse_args()
    try:
        result = verify(args.work_dir, args.baseline_ref)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, AssertionError) as exc:
        parser.exit(1, f"Package verification failed: {exc}\n")
    print(json.dumps(result, indent=2))
