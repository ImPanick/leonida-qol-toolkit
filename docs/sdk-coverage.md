# Gameplay scope and exact SDK dependencies

The vision is adjustable open-world pacing and fewer repeated interactions, with
independent choices, editable presets and restoration respecting story rules.
Native work now prioritizes handling. The Python core already implements exact
intents, rest plans/cooldowns, attributed decay/time scaling, outfit snapshots/
owned restore and conflict-aware controls. Its synthetic evidence is separate.

References: [ViceHook 0.31.0](https://github.com/0x000NULL/vicehook/releases/tag/v0.31.0),
[public SDK](https://github.com/0x000NULL/vicehook/blob/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/sdk/inc/main.h),
[plugin contract](https://github.com/0x000NULL/vicehook/blob/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/docs/PLUGINS.md),
[native declarations](https://github.com/0x000NULL/vicehook/blob/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/sdk/inc/natives.h).

| Feature | Actual documented API | Implementation or exact remaining blocker |
| --- | --- | --- |
| Offline authorization | `gameStoryKnown`, build/flow/capability metadata | These identify layouts and availability, not an authorized offline session. No documented session-mode/epoch authority exists in the pinned SDK. Production provider returns unknown; every gameplay call is gated. A future trusted, revocable public API binding is required. User confirmation is insufficient. |
| Per-car handling | `vehicleHandlingGet/Set` and named fields; named gearbox reads | Implemented native adapter: baseline, owner/readback checks, eleven independent components, update and restore. No reverse-gear mutation. |
| Grip / wheel mass | `VH_HANDLING_GRIP`, `VH_HANDLING_WHEEL_MASS` | Set affects all wheels; grip get documents the first wheel. Complete documented per-wheel baseline/read/restore is missing; no uniform baseline is assumed. |
| Suspension/damping/body roll | Generic field hashes | No documented verified physical fields/ranges for these components. No guessed hashes or offsets. |
| Speed-sensitive steering | Steering lock and fixed turn cap | No supported per-speed curve with reversible ownership; implemented fixed caps are labeled accurately. |
| Outfits | Complete `outfitSave/Apply/Release`, `pedWornKeys`, `wardrobeItems`, `itemCount` | Apply may yield five seconds and is refused during unload. No complete outfit revision/compare token or cancellable apply across character/mission transitions. Core snapshots/restore await those guarantees; no awards/unlocks are substituted. |
| Parked rest / flexible saves | `CLOCK::ADD_TO_CLOCK_TIME`, epoch/time reads, autosave/flow | A clock jump does not prove elapsed simulation, story-timer behavior or cancellation. Missing independent pause/cutscene/mode/manual-save context and correlated advance receipt. Core preview/confirm/cancel/cooldown/stationarity are implemented; native rest/save mutation stays off. |
| Day pacing | Milliseconds-per-game-minute getter | Setter `_SET_MILLISECONDS_PER_GAME_MINUTE` is still marked **guide** in the pinned header. No verified reversible pacing contract; not called. |
| Relationships | Raw relationship value/range/blocked fields | Writes skip the game's range/block checks. No attributed passive-loss event distinguishing story deltas; raw value patching is not decay control. |
| Workout/fitness | Attribute-rank reads | SDK docs omit an unproven setter; training levels/points have no supported native. Need verified passive events and bounded contribution hooks. |
| Hunger/fatigue | No confirmed attributed mechanic API | No invented needs stats/timers. Portable opt-in channels await confirmed mechanics, units and sources. |
| Precise ATM | Story cash, wallet credit/debit, stash/checking deposit | Bank/stash withdrawal and Family Savings are absent. Missing ATM context/limits/fees atomic transfer, durable operation ID and reconciliation. Parser/intents/journal work offline; no partial wallet-bank sequence or save edit. |
| Interaction shortcuts | Native menu; input claims/owners | Implemented handling actions use the existing menu without global keys. Portable chords/hold/focus/remaps exist. Other shortcuts require supported target interaction/context, not arbitrary input injection. |
| Owned weapons/shop convenience | Catalogue, give/award and price additions | These can grant items or permanently change economy; they do not provide owned-loadout protection. No grants or price overrides are used. |
| Phone/inventory friction | Read-only messages/reminders and presentation | Missing critical/story/protected-item attribution and reversible suppression. Unknown/story signals retain authority. |

The known build and free-roam flow checks are additional checks after offline
authorization, never substitutes for it. The documented SDK cannot currently
establish that authority; production gameplay reads/effects therefore remain gated.
Profiles, individual settings, import/export and the portable workflows remain.
The complete handling adapter is exercised under an authored fixture authority.
Future providers must bind the missing session/operation contracts using legitimate
documentation and authorized runtime validation, with no fabricated export or ID.
