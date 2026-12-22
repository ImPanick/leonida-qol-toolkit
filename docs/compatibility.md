# Compatibility and limitations

| Environment | Support in this release | Evidence |
| --- | --- | --- |
| Python 3.11+ standard library | Portable API and CLI | Deterministic tests; see testing instructions |
| Synthetic reference host | All four policy modules | In-memory contract fixtures, invented IDs |
| Unsupported/absent native host | Explicit refusal | No runtime lookup or native file writes |
| GTA VI or another native game build | Unavailable | No native adapter, SDK/build proof, or native runtime tests |
| Multiplayer/online/unknown mode | Unavailable | Actions refuse; decay preserves baseline |
| Windows/macOS native behavior | Unverified | No platform-specific or game runtime claim |

The current implementation was exercised on Linux with Python 3.12. Support for
the Python language version range is a source compatibility target; this does
not assert that every OS/interpreter combination was run.

No game-native mechanic is established by this code. ATM unit scale, transaction
rules/fees, confirmed relationship/workout event sources, permitted rest seats,
time advance, item unlocks, stable identities and safe restoration each require
legitimate supported API proof on an exact target build. No native identifiers,
offsets, undocumented runner behavior or proprietary implementation is assumed.

Adapters are trusted implementations, not a sandbox. A manifest is an adapter's
attestation; it is not independent proof of offline mode or compatibility. Core
snapshot checks are preliminary: atomic host revalidation is mandatory. Neither
Python typing nor a manifest can make an untrustworthy host safe.

Operation IDs and receipt caches are bounded, session-scoped portable state.
Production native ATM idempotency, crash recovery, reconciliation after uncertain
commands, save-slot changes and unload handling need durable adapter support.
The synthetic host's in-memory ledger is not that evidence. When a lease response
is lost after applying an outfit, the core cannot reconstruct ownership; the host
must reconcile/clean it up. Unsafe restoration is reported and deferred.

Decay carry resets at identity/time epoch changes and drops less than one unit
per affected channel. There is no wall-clock estimation or retrospective
catch-up work. Source attribution is mandatory: story and unknown-source events
are passed through unchanged. This package never edits saves or sets stat totals.

The input helper observes host-provided samples; it does not hook the OS, map a
gamepad, draw a native menu, consume game inputs or establish coexistence with
another mod. Hosts must provide every key observation across focus transitions.

The project uses a separate package/config/data namespace and has no mandatory
interop service. Actual pairwise compatibility with other mods, controller input,
mission behavior, in-game performance, native install/uninstall and native load/
unload remain unverified. No third-party game assets or leaked code are included.
