# Tests and performance evidence

```sh
python3 -m unittest discover -v
python3 -m leonida_qol demo
python3 -m compileall -q leonida_qol scripts tests
python3 scripts/benchmark.py --iterations 10000
```

Use Python 3.11+ and Git from the public source root. Tests use temporary toolkit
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
outside the source tree, upgrade 0.1→0.2 with user config/exports preserved, then
uninstall without deleting data. Compilation/structural Protocol tests are not
an external static type analysis. Power-loss, cross-OS, live native, real other-mod
and actual handling-course tests remain blocked or unverified.
