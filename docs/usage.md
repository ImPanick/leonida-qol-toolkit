# User workflows

```sh
python3 -m leonida_qol status
python3 -m leonida_qol features
python3 -m leonida_qol demo
python3 -m leonida_qol amount 12,34 --format comma
```

The Python `status` reports no native mutation adapter. `features` distinguishes portable logic from
blocked gameplay candidates. `amount` parses only; there is no native transaction
CLI. Input uses exact integer minor units and an explicit decimal mark, without
grouping, signs, exponents, whitespace, Unicode digits or excess precision.

## Exact offline ATM proposals

```sh
python3 -m leonida_qol --data-dir /path/to/toolkit-data intents prepare --id shopping-plan --amount 12.34 --direction withdraw
python3 -m leonida_qol --data-dir /path/to/toolkit-data intents confirm shopping-plan
python3 -m leonida_qol --data-dir /path/to/toolkit-data intents show shopping-plan
python3 -m leonida_qol --data-dir /path/to/toolkit-data intents cancel shopping-plan
```

These commands record a proposal in `intents.sqlite3`; even confirmation sends no
host action. There is deliberately no execute command. Offline proposals carry an
unknown world and cannot be passed off as a verified native request.

Programmatic `Toolkit(..., intent_journal=journal)` prepares an immutable exact
intent from its supported host quote. Explicit submit durably records confirmed
then submitted before calling the host. Success stores a correlated receipt;
repeated/restarted receipt retrieval sends no host command. A possibly committed
command or lost receipt remains submitted/uncertain and blocks new monetary
requests across restart. It is never automatically retried or resolved by editing
a balance. Actual native host idempotency/reconciliation remains unimplemented.

## Outfit definitions, snapshots and local backup

```sh
python3 -m leonida_qol --data-dir /path/to/toolkit-data presets put --file docs/preset-example.json
python3 -m leonida_qol --data-dir /path/to/toolkit-data presets list
python3 -m leonida_qol --data-dir /path/to/toolkit-data presets export > presets-backup.json
python3 -m leonida_qol --data-dir /path/to/new-toolkit-data presets import --file presets-backup.json
python3 -m leonida_qol --data-dir /path/to/toolkit-data data check
python3 -m leonida_qol --data-dir /path/to/toolkit-data data backup --destination /path/to/fresh-backup
```

Presets contain original identifiers only, no assets. Manual definitions are
`runtime_verified: false`. Existing names require explicit `--replace`. Imports
validate all records before one transaction and roll back on any failure. Names
support printable Unicode, 1–64 characters without slashes or edge whitespace;
outfits contain 1–16 unique complete slots. Imports are limited to 2 MiB and
1,000 presets. Unknown/corrupt data is preserved, never silently reset.

`OutfitController.snapshot(name)` captures a supported world/build/save identity,
character generation, full outfit and revision. `snapshot-validate --file path`
validates a serialized local snapshot only. `preview_snapshot` refuses another
identity/world; the host revalidates all unlocked items. `changes(preview)` lists
explicit slot differences. Apply returns an owned temporary lease; restore
compares the applied appearance and ownership revision, while explicit keep
relinquishes undo. Another mod's changes are never overwritten.

## Rest, contribution policies and cleanup

`rest.plan(minutes)` is read only, `rest.cancel(id)` discards the plan, and
`rest.confirm(id)` is one shot; successful duplicate confirmation returns the
same receipt. `rest.rest(minutes)` is shorthand for an explicit plan+confirm.
Rest requires safe context, a parked stationary eligible vehicle/seat and the
configured natural game-time cooldown after the previous rest ends. Moving time
backwards cannot clear that cooldown within the same identity. It is session
state, not proven native cross-process save behavior.

`decay.evaluate(event)` and `decay.delta(event)` scale one confirmed attributed
passive relationship/fitness/hunger/fatigue contribution. They never set a stat,
run a timer, apply unrelated contributors, or skip story mechanics. The host must
consume IDs once, provide elapsed game time/epoch/world and preserve the baseline
on policy failure. Unknown/unsafe/disabled contexts pass through baseline.

`Toolkit.events` contains bounded typed metadata and named filtered subscribers,
with no arbitrary payload/balance bag. Observer failures cannot replay a committed
action. Subscribers must return promptly; synchronous callbacks are not preempted.
All core host actions are blocked during notifications. See the handling guide
for its separate owned lease and per-component switches.

`Toolkit.close()` attempts outfit and handling cleanup independently. Deferred
unsafe leases remain for a later safe retry, including after the toolkit is
closed to new actions. Cleanup errors raise `OutcomeUnknown` and name incomplete
modules. Inspect `cleanup_errors`, `pending_outfit_leases`, and per-controller
`reconciliation_required`; an empty result cannot resolve a lost apply response.

Exit codes: 0 success, 2 known refusal/invalid input, 3 unknown host outcome.
Core errors are JSON on stderr; argparse usage errors are standard text/exit 2.
