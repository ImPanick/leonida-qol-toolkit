# Leonida Quality of Life Toolkit

A modular, offline single-player QoL core for precise ATM requests, bounded passive
relationship/workout decay, rest in parked vehicles, and reversible outfit presets.

**Portable development release. No GTA VI integration or native compatibility is
claimed.** Only synthetic, in-memory host behavior is implemented. All features
default to off; unsupported, unknown, and online hosts fail closed.

Original MIT-licensed code. No game assets, native identifiers, save editing,
multiplayer support, proprietary runners, or protection bypasses.

Run with Python 3.11 or newer from this directory:

```sh
python3 -m leonida_qol status
python3 -m leonida_qol demo
python3 -m unittest discover -v
```

`status` reports that no native adapter is attached. `demo` explicitly enables
features in a temporary synthetic session, exercises the public API and prints
JSON evidence. It does not launch or connect to a game or change saved settings.

| Module | Complete portable behavior | Native integration |
| --- | --- | --- |
| ATM | Exact integer parsing, explicit decimal mark, host limits/funds, quote/cancel/confirm, duplicate suppression, uncertain-outcome lockout | Unavailable |
| Relationships/workout | Independent 0.25–2.0 passive-loss multipliers, fractional carry, story/other passthrough, game-time epochs | Unavailable |
| Vehicle rest | Parked/stationary/safe-seat checks, 15–480 minute bounds, one time-jump notification per subscriber | Unavailable |
| Outfits | Character-bound preset capture/preview, unlocked-item validation, temporary ownership lease, conditional restore/keep | Unavailable |
| Local data/input | Transactional SQLite preset sidecar, versioned JSON import/export, portable focus/fresh-press helper | No native input hooks |

The core never edits native saves, manufactures money, applies item unlocks, or
suppresses story losses. A future trusted adapter must preserve game rules and
prove each capability independently. Synthetic mechanic names are abstractions,
not claims about mechanics in any game build.

- [Installation, update and uninstall](docs/installation.md)
- [Configuration](docs/configuration.md) and [safe defaults](docs/default-config.json)
- [User guide and local backups](docs/usage.md)
- [Compatibility and limitations](docs/compatibility.md)
- [Typed runtime contract](docs/runtime-contract.md)
- [Testing](docs/testing.md) and [contribution/export workflow](docs/contributing.md)

This project is independent of Pantheon, Take a Leak and other Leonida projects.
It has no dependency on their code, services, data or configuration. See [LICENSE](LICENSE).
