# Tests

Run from the public source root with Python 3.11+ and Git:

```sh
python3 -m unittest discover -v
python3 -m leonida_qol demo
python3 -m compileall -q leonida_qol scripts tests
```

No third-party test runner or network service is required. Tests use temporary
directories and synthetic identifiers. They do not inspect a game installation.

| Test group | Coverage |
| --- | --- |
| `test_money_config` | Exact units/locale/precision/overflow, deterministic value round trips, safe flags, bounds, strict JSON/config versions |
| `test_atm` | Conservation in the synthetic host, funds/capacity, quote/cancel, concurrent confirm, focus/stale context, atomic host checks, uncertainty, capabilities/protocol/mode |
| `test_outfits_rest` | Complete unlocked presets, ownership restoration, other-mod/scene/death/slot changes, deferred cleanup, lost response, parked rest bounds, time jump, observer errors/reentry |
| `test_decay_input` | Independent bounded scaling, story/other preservation, fractions, duplicate/epoch/game-time behavior, baseline fallback, fresh press/focus/conflicts |
| `test_storage_cli` | SQLite restart, Unicode JSON round trip, corrupt/newer schema, transaction rollback on conflict/full/locked/readonly database, two writers, real CLI entry point, Python socket-blocked demo |
| `test_release` | Private/generated path guards, forced-stage rejection, copied private-content and symlink rejection, Git export-ignore, deterministic clean public archives |

The socket-blocked demo test prevents Python socket creation/connection in that
subprocess. It is not an OS network-namespace test. Compilation and structural
Protocol checks do not establish a full external static-type analysis.

After creating a public archive, extract it into a fresh directory and repeat
the suite and demo. For package lifecycle validation, install/update/uninstall
in a dedicated disposable virtual environment, run the installed `leonida-qol`
from outside the source directory, and confirm preset exports survive.

Native evidence is absent: no actual ATM transactions, appearance changes, game
time advance, decay hooks, game input consumption, save compatibility, other-mod
coexistence or performance has been tested in GTA VI. No native release should
be inferred from portable test success.
