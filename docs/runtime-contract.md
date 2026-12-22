# Typed runtime contract, protocol 1

[`Runtime`](../leonida_qol/runtime.py) is a Python `Protocol`; data lives in
[`models.py`](../leonida_qol/models.py). The package includes `py.typed`. Runtime
structural checks establish method presence only, not correctness. The reference
host is [`SimulationRuntime`](../leonida_qol/simulation.py). There is no native
implementation.

## Manifest and identity

A manifest declares its adapter ID, protocol version, `HostKind`, and an explicit
set of `Capability` values. Unknown protocols and absent capabilities refuse.
A future native manifest must name an exact target build and an HTTPS supported
API reference. These are trusted claims requiring external validation.

Every context carries session/profile/character/generation identity, context
revision, scene epoch, time epoch, game minutes, mode, input focus and safety
conditions. Native entity handles or plates alone are insufficient identity.
Unknown conditions must fail closed. Mission, cutscene, threat, pursuit, death,
pause, online/unknown mode, and wrong feature focus block new actions.

The host must increment revisions on any relevant external change and validate
the entire expected context atomically with each mutation. A change between a
read and execution must produce a known refusal before any effect. A local
Python lock protects only this toolkit, not another mod or a game process.

## Commands and receipts

| Method | Required semantics |
| --- | --- |
| `account()` | Read confirmed balances, integer unit scale, transaction limits/increment/capacity and account revision |
| `transact(request)` | Atomically revalidate context, account revision, funds, capacity and all game rules/fees; correlate exact requested units and direction; never synthesize money |
| `capture_outfit(expected)` / `wardrobe(expected)` | Current character model, explicit valid slots, current appearance and confirmed unlocked identifiers; consistent with expected context |
| `apply_outfit(preview)` | Revalidate preview/context/unlocks; acquire an owned undo lease before effects; atomically apply the full valid outfit or leave the prior valid state |
| `restore_outfit(lease)` | Compare identity, ownership revision and applied outfit; restore only the toolkit's owned contribution if currently safe and original items remain valid |
| `release_outfit(lease)` | Explicitly relinquish owned undo metadata without applying appearance changes |
| `advance_time(request)` | Revalidate parked/speed/5-second stationarity/safe seat/protected state and all game rules; one supported 15–480-minute operation, one correlated time-jump receipt |

Every command ID is globally unique for a toolkit instance and must be
idempotent at the host boundary. Reusing an ID with different contents is an
error. Production native hosts need a durable ledger and reconciliation across
restart; caches in this package are not a substitute. The toolkit limits itself
to 256 prepared operations per instance, 16 observers including its decay
observer, 256 decay channels and 512 cached decay decisions. The synthetic host
has a 2,048-entry ledger limit per command/event type and no native persistence.

`ToolkitError` from a host command means a known refusal **before effects**.
After a possible commit, throw `OutcomeUnknown`, or another non-`ToolkitError`
exception. Lost, malformed or uncorrelated success receipts are treated as an
unknown outcome. Never disguise a partial commit as a known refusal. Monetary,
appearance and time controllers block further related changes after uncertainty.
Reconciliation is intentionally not guessed or automatically retried here.

Rest subscribers receive one `TimeJump` and cannot submit host actions while
notification is in progress. Exceptions are isolated and reported by subscriber
name; the committed time advance is retained. Hosts still own their native
simulation's bounded time-jump handling, scheduling and interruption semantics.

## Passive decay callback

Supply `DecayEvent` only for a confirmed contribution: unique event ID, identity,
time epoch, monotonic sequence per mechanic/channel, bounded elapsed **game**
seconds, baseline integer units, mechanic and source. No wall-clock calculations
or absolute stat totals are accepted. Invoke `DecayPolicy.evaluate` once during
the supported event hook, validate its correlation and consume the event once.
Default to baseline if the callback fails. Apply unrelated contributions
independently; the core does not aggregate or overwrite other contributors.

Story and unknown-source contributions pass through unchanged. Passive loss may
use independent 2500–20000 basis-point multipliers. Fractional units carry per
channel, preventing a sequence of small losses from rounding to zero forever.
Duplicates return the cached decision while available; older/out-of-order events
fall back to baseline. Host event deduplication remains mandatory. Epoch changes
clear carry and caches, without synthesizing catch-up events.

## Lifecycle and implementation gate

Reject unknown/online contexts, isolate state per toolkit/profile, preserve
game transaction/story/unlock rules, and restore only owned contributions. A
generation/slot/session change invalidates old ownership. Restore can be deferred
in unsafe contexts, and must not overwrite externally changed appearances.
Native crash/unload recovery requires the host's own durable ownership records.

Before implementing a native adapter, demonstrate each advertised operation on
a legitimate supported offline build, with public supported-interface references
and exact-build conformance tests. Do not add native save editing, leaked data,
unknown runners, protection bypasses or multiplayer support. Without that proof,
retain `UnsupportedRuntime` and the standalone synthetic demonstration.
