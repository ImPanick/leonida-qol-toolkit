"""Real portable entry point. Host-changing actions exist only in the synthetic demo."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Sequence
from uuid import uuid4
from dataclasses import asdict

from .config import ToolkitConfig
from .core import Toolkit
from .config_editor import ConfigWorkspace, HANDLING_PRESETS, PRESETS
from .controls import Binding, validate_bindings
from .features import feature_matrix
from .handling_models import HandlingProfile
from .intents import ATMIntent, IntentJournal, IntentState
from .demo import run_demo
from .errors import OutcomeUnknown, ToolkitError
from .jsonio import decode
from .models import Direction, MoneyRules, WorldStamp
from .money import AmountFormat, parse_amount
from .storage import PresetStore, parse_preset, preset_dict
from .unsupported import UnsupportedRuntime
from .snapshots import parse_snapshot, snapshot_dict


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Portable offline QoL core; no native GTA integration.")
    result.add_argument("--config", type=Path, help="Explicit versioned JSON configuration")
    result.add_argument("--data-dir", type=Path, help="Toolkit sidecar folder (never a native save folder)")
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Show unsupported native host and safe defaults")
    commands.add_parser("config-defaults", help="Print the safe default configuration")
    commands.add_parser("demo", help="Run an explicitly synthetic, deterministic scenario")
    commands.add_parser("features", help="Report portable capabilities and blocked runtime candidates")
    config = commands.add_parser("config", help="Reviewable presets, overrides, validation and resets")
    edits = config.add_subparsers(dest="config_command", required=True)
    for name in ("show", "export", "validate", "preset", "set", "reset", "import"):
        command = edits.add_parser(name)
        if name != "validate":
            command.add_argument("--output", type=Path, help="Create a new file; existing files are never overwritten")
        if name == "preset":
            command.add_argument("--name", choices=PRESETS)
            command.add_argument("--handling", choices=HANDLING_PRESETS)
        if name == "set":
            command.add_argument("--path", required=True)
            command.add_argument("--value", required=True, help="JSON value, such as true or 7500")
        if name == "reset":
            command.add_argument("--feature", default="all")
        if name == "import":
            command.add_argument("--file", type=Path, required=True)
    controls = commands.add_parser("controls", help="Validate bindings against explicit external reservations")
    controls.add_argument("--reserved-file", type=Path)
    handling = commands.add_parser("handling-profile", help="Print an abstract handling profile; no host actions")
    handling.add_argument("--name", choices=HANDLING_PRESETS, default="stock")
    intents = commands.add_parser("intents", help="Offline proposals only; no execute command")
    intent_commands = intents.add_subparsers(dest="intent_command", required=True)
    intent_commands.add_parser("list")
    for name in ("confirm", "cancel", "show"):
        intent_commands.add_parser(name).add_argument("intent_id")
    prepare = intent_commands.add_parser("prepare")
    prepare.add_argument("--amount", required=True)
    prepare.add_argument("--direction", choices=[d.value for d in Direction], required=True)
    prepare.add_argument("--decimals", type=int, default=2)
    prepare.add_argument("--format", choices=[f.value for f in AmountFormat], default="dot")
    prepare.add_argument("--profile", default="local")
    prepare.add_argument("--id")
    data = commands.add_parser("data", help="Inspect/backup only the existing toolkit preset database")
    data_operations = data.add_subparsers(dest="data_command", required=True)
    data_operations.add_parser("check")
    data_operations.add_parser("backup").add_argument("--destination", type=Path, required=True)
    snapshots = commands.add_parser("snapshot-validate", help="Validate a local outfit snapshot only")
    snapshots.add_argument("--file", type=Path, required=True)
    amount = commands.add_parser("amount", help="Parse an amount only; makes no transaction")
    amount.add_argument("text")
    amount.add_argument("--format", choices=[f.value for f in AmountFormat], default="dot")
    amount.add_argument("--decimals", type=int, default=2)
    presets = commands.add_parser("presets", help="Manage local preset identifiers only")
    operations = presets.add_subparsers(dest="preset_command", required=True)
    operations.add_parser("list")
    operations.add_parser("export")
    for name in ("show", "delete"):
        operations.add_parser(name).add_argument("name")
    for name in ("put", "import"):
        operation = operations.add_parser(name)
        operation.add_argument("--file", type=Path, required=True)
        operation.add_argument("--replace", action="store_true")
    return result


def _read(path: Path) -> str:
    try:
        with path.open("r", encoding="utf-8") as handle:
            value = handle.read(2_097_153)
        if len(value.encode("utf-8")) > 2_097_152:
            raise ToolkitError("json_size", "Preset input exceeds 2 MiB.")
        return value
    except (OSError, UnicodeError) as exc:
        raise ToolkitError("file_read", f"Cannot read preset input: {exc}") from exc


def _presets(args: argparse.Namespace) -> dict[str, object]:
    directory = _directory(args)
    with PresetStore(directory) as store:
        command = args.preset_command
        if command == "list":
            return {"presets": [preset_dict(p) for p in store.list()], "runtime_verified": False}
        if command == "show":
            return {"preset": preset_dict(store.get(args.name)), "runtime_verified": False}
        if command == "export":
            return decode(store.export_json())
        if command == "delete":
            store.delete(args.name)
            return {"deleted": args.name}
        text = _read(args.file)
        if command == "put":
            preset = parse_preset(decode(text))
            store.put(preset, replace_existing=args.replace)
            return {"stored": preset.name, "runtime_verified": False}
        count = store.import_json(text, replace_existing=args.replace)
        return {"imported": count, "runtime_verified": False}


def _directory(args: argparse.Namespace) -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    return args.data_dir if args.data_dir is not None else base / "leonida-qol-toolkit"


def _workspace(path: Path | None) -> ConfigWorkspace:
    if path is None:
        return ConfigWorkspace()
    text = _read(path)
    if len(text.encode("utf-8")) > 65_536:
        raise ToolkitError("config_size", "Configuration exceeds 64 KiB.")
    value = decode(text, maximum_bytes=65_536)
    return ConfigWorkspace.from_dict(value) if isinstance(value, dict) and "workspace_version" in value else ConfigWorkspace.from_config(ToolkitConfig.from_dict(value))


def _write_new(path: Path, payload: dict[str, object]) -> None:
    raw = path.expanduser().absolute()
    if ".." in raw.parts or any(part.is_symlink() for part in (raw, *raw.parents)):
        raise ToolkitError("config_path", "Config output cannot traverse symbolic links or parent paths.")
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if len(text.encode("utf-8")) > 65_536:
        raise ToolkitError("config_size", "Canonical configuration exceeds 64 KiB.")
    try:
        descriptor = os.open(raw, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError as exc:
        raise ToolkitError("config_write", f"Cannot create a fresh configuration file: {exc}") from exc


def _configure(args: argparse.Namespace) -> dict[str, object]:
    workspace = _workspace(args.config)
    if args.config_command == "preset":
        workspace = workspace.select(args.name, args.handling)
    elif args.config_command == "set":
        workspace = workspace.set(args.path, decode(args.value, maximum_bytes=32_768))
    elif args.config_command == "reset":
        workspace = workspace.reset(args.feature)
    elif args.config_command == "import":
        workspace = _workspace(args.file)
    payload = workspace.to_dict()
    if args.config_command == "validate":
        return {"valid": True, "effective_config": payload["effective_config"], "divergence": payload["divergence"]}
    if args.output is not None:
        _write_new(args.output, payload)
    return payload


def _intents(args: argparse.Namespace) -> dict[str, object]:
    with IntentJournal(_directory(args)) as journal:
        operation = args.intent_command
        if operation == "prepare":
            rules = MoneyRules(decimals=args.decimals, maximum=2**63 - 1)
            intent = ATMIntent(args.id if args.id is not None else f"offline:{uuid4().hex}", args.profile, WorldStamp(),
                               parse_amount(args.amount, rules, AmountFormat(args.format)), Direction(args.direction), args.decimals)
            journal.prepare(intent)
            return {"intent": asdict(intent), "state": "draft", "host_action_submitted": False}
        if operation in {"confirm", "cancel"}:
            state = journal.get(args.intent_id)[1]
            target = IntentState.CONFIRMED if operation == "confirm" else IntentState.CANCELLED
            journal.transition(args.intent_id, state, target)
        records = [journal.get(args.intent_id)] if operation != "list" else journal.list()
        return {"intents": [{"intent": asdict(intent), "state": state.value, "receipt": asdict(receipt) if receipt else None}
                            for intent, state, receipt in records], "unresolved": journal.unresolved(), "host_action_submitted": False}


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        config = ToolkitConfig.load(args.config) if args.config is not None and args.command != "config" else ToolkitConfig()
        if args.command == "config":
            payload = _configure(args)
        elif args.command == "features":
            payload = {"features": feature_matrix(UnsupportedRuntime(), config), "native_verified": False}
        elif args.command == "controls":
            reserved = decode(_read(args.reserved_file)) if args.reserved_file is not None else []
            if not isinstance(reserved, list) or len(reserved) > 64:
                raise ToolkitError("bindings", "External reservations must be a list of at most 64 bindings.")
            validate_bindings(config.controls, tuple(Binding.from_dict(value) for value in reserved))
            payload = {"valid": True, "bindings": len(config.controls), "native_input_consumption_verified": False}
        elif args.command == "handling-profile":
            payload = {"profile": HandlingProfile.named(args.name).to_dict(), "native_verified": False}
        elif args.command == "intents":
            payload = _intents(args)
        elif args.command == "snapshot-validate":
            payload = {"snapshot": snapshot_dict(parse_snapshot(decode(_read(args.file)))), "native_verified": False}
        elif args.command == "data":
            directory = _directory(args)
            if not (directory / "toolkit.sqlite3").is_file():
                raise ToolkitError("storage_missing", "No existing toolkit preset sidecar is available.")
            with PresetStore(directory) as store:
                if args.data_command == "backup":
                    payload = {"backup": str(store.backup(args.destination)), "schema_version": 1}
                else:
                    payload = {"integrity": "ok", "schema_version": 1, "preset_count": len(store.list())}
        elif args.command == "status":
            payload = Toolkit(UnsupportedRuntime(), config).status()
        elif args.command == "config-defaults":
            payload = ToolkitConfig().to_dict()
        elif args.command == "demo":
            payload = run_demo(config if args.config is not None else None)
        elif args.command == "amount":
            rules = MoneyRules(decimals=args.decimals, maximum=2**63 - 1)
            payload = {"minor_units": parse_amount(args.text, rules, AmountFormat(args.format)), "decimals": args.decimals,
                       "transaction_submitted": False}
        else:
            payload = _presets(args)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    except ToolkitError as exc:
        print(json.dumps({"error": exc.code, "message": str(exc)}), file=sys.stderr)
        return 2
    except OutcomeUnknown as exc:
        print(json.dumps({"error": "outcome_unknown", "message": str(exc)}), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
