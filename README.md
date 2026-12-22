# Leonida Quality of Life Toolkit

A modular offline single-player policy core with exact ATM intents, configurable
relationship/fitness/needs pacing, parked rest, outfit snapshots and Vehicle
Handling Overhaul. Every gameplay feature is opt-in and defaults to off.

**Portable release 0.2.0. No GTA VI native integration or gameplay compatibility
is claimed.** The included runtime is synthetic and in memory. The ordinary CLI
uses an explicit unsupported host. No game files or runners are accessed.

```sh
python3 -m leonida_qol status
python3 -m leonida_qol demo
python3 -m leonida_qol features
python3 -m unittest discover -v
```

`demo` explicitly enables temporary synthetic fixtures and exercises the real
portable entry point. It restores outfit/handling baselines, demonstrates bounded
rest and attributed contribution pacing, and proves durable ATM restart behavior.
It does not connect to a game or change user settings.

| Module | Implemented portable behavior | Native status |
| --- | --- | --- |
| ATM | Exact integer input; quote/cancel/confirm; durable intent CAS and receipt replay; uncertain outcomes block across restart | Blocked |
| Relationship/fitness/hunger/fatigue | Independent bounded contribution and time scaling; fractional carry; story/unknown passthrough; no forced timers or stat totals | Blocked |
| Parked rest | Plan/confirm/cancel, one-shot receipts, context/stationarity checks, natural game-time cooldown, bounded time jumps | Blocked |
| Outfits | Valid unlocked complete presets, world/identity-bound snapshots and diffs, owned temporary apply/restore/keep | Blocked |
| Vehicle Handling Overhaul | Stock, Arcade, Balanced, Realistic and Custom abstract profiles; per-component switches/class scaling; verified-baseline composition; owned apply/restore | Blocked |
| Configuration/controls | Original, Balanced, Free Roam and Custom starting points; fine overrides, divergence, reset/import/export; conflict-aware chords/holds/remaps | Standalone logic only |
| Data/events | Toolkit-only SQLite, integrity checks/backups, optimistic preset updates; bounded typed events/contribution deltas | No native saves |

Inventory/phone friction, flexible native saves, travel/HUD, owned weapon loadouts,
fuel, camera, shops and replay/bookmark candidates are listed by `features` as
blocked dependencies. No gameplay behavior is fabricated for those candidates.

- [Install, update, uninstall](docs/installation.md)
- [Configuration, overrides and reset](docs/configuration.md) / [safe defaults](docs/default-config.json)
- [CLI and user workflows](docs/usage.md)
- [Vehicle handling profiles and acceptance](docs/handling.md)
- [Feature status](docs/feature-status.md) / [compatibility](docs/compatibility.md)
- [Runtime protocol](docs/runtime-contract.md) / [security and data](docs/security-and-data.md)
- [Tests and performance](docs/testing.md) / [contribution and source export](docs/contributing.md)

Independent original code is licensed under the standard [MIT license](LICENSE).
Rockstar retains full ownership of its assets. No Rockstar or third-party game
assets, leaked/proprietary code, native identifiers, save editors, protection
bypasses or multiplayer features are included. This project is unaffiliated with
Rockstar and independent of Pantheon, Take a Leak and other Leonida projects.
