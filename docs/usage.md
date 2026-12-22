# User guide

## Inspect and demonstrate

```sh
python3 -m leonida_qol status
python3 -m leonida_qol demo
python3 -m leonida_qol amount 12.34
python3 -m leonida_qol amount 12,34 --format comma
```

The first command reports an absent native host. The second runs an entirely
synthetic scenario through the same core API used by tests. `amount` only parses
text into integer minor units; it cannot submit a transaction. Dot/comma decimal
format is explicit. Grouping, signs, exponent notation, whitespace, Unicode
digits and excess decimal precision are refused. There is no guessing from the
operating system locale.

Exit status is 0 for success, 2 for a known refusal/invalid input, and 3 for an
unknown host-command outcome. Errors from the core are JSON on stderr. Argparse
usage errors use its standard text format and exit 2.

Programmatic `toolkit.status()` includes per-controller `reconciliation_required`
flags and `pending_outfit_leases`. An empty cleanup result does not resolve an
unknown apply outcome; check those flags and the original exception. No native
reconciliation procedure is provided in this release.

## Local outfit presets and backups

Presets hold original character/slot/item identifiers only. No assets are stored.
The supplied example uses invented identifiers with no meaning in a game:

```sh
python3 -m leonida_qol --data-dir /path/to/toolkit-data presets put --file docs/preset-example.json
python3 -m leonida_qol --data-dir /path/to/toolkit-data presets list
python3 -m leonida_qol --data-dir /path/to/toolkit-data presets show "Synthetic evening"
python3 -m leonida_qol --data-dir /path/to/toolkit-data presets export > presets-backup.json
python3 -m leonida_qol --data-dir /path/to/new-toolkit-data presets import --file presets-backup.json
```

`put` and `import` reject existing names unless `--replace` is explicit. Imports
validate every record before one transaction and roll back the entire import on
a conflict or write failure. Imports are bounded to 2 MiB/1,000 presets. Names
may contain printable Unicode; they are 1–64 characters with no slashes or
leading/trailing spaces. A preset contains 1–16 distinct explicit slots.
Local definitions are marked `runtime_verified: false`; a native host would
still have to validate the model, complete slot set and every unlocked item.

`presets delete "Synthetic evening"` removes that local preset only. A corrupt or
newer sidecar is never silently reset. Preserve it, create a fresh data directory
and import the last good JSON export. The toolkit does not inspect or modify
native saves.

## Programmatic controllers

```python
from leonida_qol import FeatureToggles, Toolkit, ToolkitConfig
from leonida_qol.models import Direction, Focus
from leonida_qol.simulation import SimulationRuntime

host = SimulationRuntime()  # synthetic, in-memory only
host.set_context(focus=Focus.ATM)
toolkit = Toolkit(host, ToolkitConfig(FeatureToggles(atm=True)))
quote = toolkit.atm.quote("12.34", Direction.DEPOSIT)
receipt = toolkit.atm.submit(quote.operation_id)
toolkit.close()
```

ATM quote/cancel/submit IDs are single use; repeated confirmation returns the
same successful receipt without another host command. A stale quote needs a new
quote and confirmation. An uncertain outcome locks further monetary commands
for that instance; host reconciliation is required. Never automatically retry
or reconstruct a balance after a timeout.

Outfits use `capture(name)`, `preview(preset)`, `apply(preview.operation_id)`, then
`restore(lease.token)` or explicit `keep(lease.token)`. Only one owned temporary
outfit may be active. `close()` attempts owned restoration and returns statuses.
`deferred_unsafe` retains the lease for a later safe `restore`/`close` retry,
including after the instance has closed to new actions. `superseded`,
`identity_changed`, and `original_invalid` report a skipped restore. Never assume
that closing in an unsafe context restored an outfit.

Rest uses `rest.rest(minutes)` only with an eligible context and vehicle. Named
subscribers receive one finite `TimeJump` event; failing subscribers are listed
in the result and do not replay the completed action. Subscribers must return
promptly; synchronous callbacks cannot be preempted. Callback-triggered host
actions are refused to prevent recursive time advances.

`decay.evaluate(event)` returns a contribution decision; it never writes a stat.
Only the host's current, confirmed passive event is adjustable. The host must
consume each event once and retain its own other contributions. Paused, disabled,
stale, unsafe and unsupported contexts pass through the baseline.
