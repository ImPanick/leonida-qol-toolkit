"""Real portable entry point. Host-changing actions exist only in the synthetic demo."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Sequence

from .config import ToolkitConfig
from .core import Toolkit
from .demo import run_demo
from .errors import OutcomeUnknown, ToolkitError
from .jsonio import decode
from .models import MoneyRules
from .money import AmountFormat, parse_amount
from .storage import PresetStore, parse_preset, preset_dict
from .unsupported import UnsupportedRuntime


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Portable offline QoL core; no native GTA integration.")
    result.add_argument("--config", type=Path, help="Explicit versioned JSON configuration")
    result.add_argument("--data-dir", type=Path, help="Toolkit sidecar folder (never a native save folder)")
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Show unsupported native host and safe defaults")
    commands.add_parser("config-defaults", help="Print the safe default configuration")
    commands.add_parser("demo", help="Run an explicitly synthetic, deterministic scenario")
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
    base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    directory = args.data_dir if args.data_dir is not None else base / "leonida-qol-toolkit"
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


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        config = ToolkitConfig.load(args.config) if args.config is not None else ToolkitConfig()
        if args.command == "status":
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
