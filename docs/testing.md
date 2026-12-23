# Tests and performance evidence

```sh
python3 -m unittest discover -v
python3 -m leonida_qol demo
python3 -m compileall -q leonida_qol scripts tests
python3 scripts/benchmark.py --iterations 10000
```

Use Python 3.11+, Git, C++17 `g++` and a Lua 5.4 shared library from the public source root.
Tests use temporary toolkit
files, synthetic identifiers and the standard unittest runner; no network service
or game is required. Real module entry-point tests exercise command JSON/exit
codes, editable preset workspaces, reset/import/export, exact offline intents,
external control reservations, data backup, handling profiles and the full demo.

| Group | Acceptance coverage |
| --- | --- |
| Money/config/ATM | Exact units/locale/overflow, safe flags, funds/capacity, single submission/cancel/concurrency/stale context/unknown response |
| Config/controls v2 | All preset combinations off by default; explicit override precedence/divergence, per-feature/full reset, fine tuning, schema compatibility; chords/hold/focus/reserved conflicts/atomic remaps |
| Durable intents | Legal CAS, exact immutable identity/world/amount, duplicate/collision, restart receipt replay/uncertainty, pre-submit disk refusal and post-commit journal failure |
| Handling | Master off/handling only, eight independent switches, stock identity, profile/class/host bounds, missing baseline/ownership, per-vehicle scope, atomic races, competing mods, deferred restore and lost reply |
| Contracts v2 | World/build/save mismatch, outfit snapshot/diff/schema/identity, rest plan/cancel/duplicate/cooldown/time rollback, needs/time scaling, owned deltas, event bounds/reentry/errors, sidecar backups/symlink ancestry/CAS |
| Storage/CLI/release | Unicode/restart/import rollback/full/lock/readonly/two writers, Python socket-blocked real demo, private forced-stage/content/symlink guards, Git export-ignore and deterministic clean ZIP |

The benchmark runs exact parsing, passive contribution events, config edit/reset
and keyed lookups in a 1,000-preset SQLite catalog. It records interpreter/platform,
time per operation, traced peak allocations and cache sizes. Timings include
tracemalloc overhead and vary by machine. Config editing is CLI/session setup
work, not per-frame work. No native frame-time, driving feel, physics, input
latency or game performance claim follows from these measurements.

Validate the delivered ZIP by extracting into a fresh directory and repeating
the complete suite/demo. Package lifecycle evidence must run the installed CLI
outside the source tree, upgrade 0.1→current with user config/exports preserved, then
uninstall without deleting data. Compilation/structural Protocol tests are not
an external static type analysis. Power-loss, cross-OS, live native, real other-mod
and actual handling-course tests remain blocked or unverified.

## GitHub Actions

`.github/workflows/ci.yml` runs the deterministic suite, history/source audit,
compilation and standalone demo on Python 3.11/3.12/3.13 under Ubuntu 24.04.
Its separate Python 3.12 package job pins setuptools/wheel, builds a wheel,
checks an offline 0.1-to-current upgrade, installed console execution, data retention,
uninstall, a fresh source ZIP extraction/test run, and a separate Lua distribution
ZIP extraction/entry-point fixture run. Actions are pinned to full
upstream commit SHAs; job token permissions are read only and checkout credentials
are not persisted. Build-tool setup downloads precede the network-free package/test
commands. A configured workflow is not evidence that a remote run passed; check the
actual GitHub Actions run for its commit before making that claim.

```sh
python3 scripts/audit_public.py --history --attribution
python3 scripts/verify_package.py --baseline-ref a7635325b2e773533d37650c23625cfdd3064a58 --work-dir /path/outside/repository/new-check
```

The package check requires setuptools 84.2.1 and wheel 0.48.0 already installed.
The Git history check scans all reachable committed paths/content, including removed
files, and redacts matching credential bytes in diagnostics. It is a bounded
pattern audit, not a proof that arbitrary secrets cannot exist.

## Native handling contracts and build

`python3 scripts/test_native.py` compiles policy contracts and the actual
`DllMain`/script/menu adapter against an original SDK fixture. It covers every
independent component, defaults, profiles, no stacking, bounds, world/vehicle/
baseline races, competing owners, per-field restore, deferred cleanup, uncertain
writes and schema-safe settings. `--sanitize` adds AddressSanitizer and
UndefinedBehaviorSanitizer. This needs no SDK binary or game.

The native CI job builds the x64 `.asi` against four hash-pinned public ViceHook
0.31.0 headers with MinGW-w64. Native IDs are checked against that source; the PE
architecture and imported runtime libraries are checked. The compiled beta
artifact is retained separately. This is compilation and fixture evidence only;
the repeatable in-game driving/lifecycle matrix is in the native handling guide.

## ViceHook fixture coverage

`python3 scripts/test_vicehook.py` syntax compiles the original Lua files and
loads the actual `main.lua` against a strict original SDK fixture. Ubuntu's
`liblua5.4-0` provides the interpreter; no test is silently skipped if missing.
Use `--mod-root /path/to/extracted/scripts/leonida_qol` to check the packaged files.
The fixture covers native names/argument counts and fault caching; clock/speed
format and read throttling; independent switches/presets/reset/persistence; owned
markers, duplicate/limit/unknown-data guards; mission/save/player event blocking;
unsafe/changed contexts and time rollback; paused disable and unload cleanup;
and marker/storage uncertainty without replay. These are fixture assertions,
not game acceptance evidence. Live acceptance remains listed in the integration doc.
