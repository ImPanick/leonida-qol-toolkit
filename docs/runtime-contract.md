# Typed runtime contract, protocol 2

[`Runtime`](../leonida_qol/runtime.py) is a Python `Protocol`; data lives in
[`models.py`](../leonida_qol/models.py). The package includes `py.typed`. Protocol 1 adapters are refused by protocol 2. Runtime
structural checks establish method presence only, not correctness. The reference
host is [`SimulationRuntime`](../leonida_qol/simulation.py). There is no native
implementation of this complete Python protocol. The separate C++
[handling adapter](native-handling.md) binds a smaller documented SDK surface;
it does not advertise native ATM/rest/decay/outfit capabilities to this protocol.

## Manifest and identity

A manifest declares its adapter ID, protocol version, `HostKind`, and an explicit
set of `Capability` values. Unknown protocols and absent capabilities refuse.
A future native manifest must name an exact target build and an HTTPS supported
API reference. These are trusted claims requiring external validation.

Every context carries an explicit `WorldStamp` (world/build/save schema, supported flag), session/profile/character/generation identity, context
revision, scene epoch, time epoch, game minutes, mode, input focus and safety
conditions. Native entity handles or plates alone are insufficient identity.
Unknown conditions/worlds must fail closed. The exact world stamp must be advertised in `Manifest.worlds`; a native build must match the attested target build. These are trusted claims, not proof. Mission, cutscene, threat, pursuit, death,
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
restart; caches in this package are not a substitute. The optional toolkit-only `IntentJournal` durably records exact intents and state before submission, and receipts afterward; unresolved rows block future monetary requests across restart. The offline intent CLI cannot execute. Native host durable idempotency/reconciliation is still required.

The toolkit limits itself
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
seconds, world stamp, baseline integer units, mechanic and source. No wall-clock calculations
or absolute stat totals are accepted. Invoke `DecayPolicy.evaluate` once during
the supported event hook, validate its correlation and consume the event once.
Default to baseline if the callback fails. Apply unrelated contributions
independently; the core does not aggregate or overwrite other contributors.

Story and unknown-source contributions pass through unchanged. Passive contributions may
use independent 2500–20000 basis-point contribution and time multipliers, with the combined exact ratio constrained to 0.25–2.0. Hunger/fatigue are separate attributed streams behind the `NEEDS` capability; no needs timer/stat is invented. Fractional units carry per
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

## Handling, snapshots and events

`read_handling(expected)` returns a `HandlingBaseline` with exact character/world/
vehicle ID/generation/class, typed values and valid ranges, a revision, verified
baseline evidence and explicit available ownership. Missing/unknown/reserved
baselines refuse. Abstract units are supplied by the adapter; none are game
constants. `apply_handling(preview)` atomically revalidates identity/context,
baseline revision/ranges/availability, then acquires an owned `HandlingLease`.
`restore_handling(lease)` compares current applied values and ownership revision,
restores only that vehicle in a safe parked context, defers temporary absence/
unsafe contexts and preserves external changes. No global class overrides or
native files are permitted. Native cleanup after missing replies is host work.

`OutfitSnapshot` schema 1 binds full outfit identifiers to character generation,
world/build/save schema and a captured revision. A snapshot is a definition, not
an authorization: preview/apply still require current supported context/unlocks.

`ContributionDelta` schema 1 retains baseline/source and an owned difference;
nonpassive sources cannot be adjusted. `DomainEvent` schema 1 contains bounded
identity/topic/operation/outcome metadata and sequence, no arbitrary payload.
Event histories default to 128 (maximum 512); at most 16 subscribers with up to
16 topics each. Observer failures are isolated; diagnostic failure cannot turn a
committed command into a known refusal. Callbacks must return promptly.

Rest plans are read only; confirmation is one shot and successful repeats return
the cached receipt. Cooldown uses natural game minutes after the prior rest ends
for the same identity/world; backwards game time does not clear it. Cooldown is
portable session state, not proven native persistence. Configuration changes
require closing/restoring active contributions and constructing a new instance.
