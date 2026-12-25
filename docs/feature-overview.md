# The toolkit vision and module status

Leonida QoL is meant to give players more say over the small systems that shape
an open world: driving feel, daily routines, money interactions, clothing and
controls. It brings those choices together as optional modules. Keep the original
experience where you like it, adjust the parts that get in your way, and retain
story rules and progression.

The project has three distinct levels of implementation:

- **SDK adapter implemented:** code connects the feature to the documented game
  SDK. The current beta exposes handling configuration/menu; gameplay application
  is gated until a supported host can authorize an offline story session.
- **Portable behavior implemented; awaiting binding:** the underlying behavior
  works in the offline core, but has no supported game connection or game control.
- **Planned; not implemented:** a design goal, not a working feature.

The SDK adapter has build and host-fixture evidence. Live game behavior and
interoperability still need validation; profile names describe starting points,
not a measured simulation model.
The pinned SDK has no trusted session-mode/epoch authority. That missing binding
gates gameplay reads/effects, including the retained handling adapter; it does not
remove the implementation or turn a player checkbox into authorization.

## Choose how you play

**Original, Balanced, Free Roam and Custom** are editable starting points, not
locked modes. An explicit adjustment survives selecting another preset. Individual
switches, numeric values, per-feature/full reset and import/export are implemented
for native handling and for the portable configuration workspace. Native handling
starts off, as do the portable gameplay modules. A preset never turns an unbound
module into a game feature.

**Stock, Classic/Arcade, Balanced, Realistic and Custom** separately describe the
handling starting values. A player can mix those values with individual overrides,
component switches, overall strength and measured light/medium/heavy mass-band
scaling. The guarded implementation captures the car's current values and uses that first
baseline for updates, so applying an adjustment again does not stack multipliers.

## What each module is meant to offer

| Module | Player benefit | Status today |
| --- | --- | --- |
| Per-car handling | Tune mass, steering lock, brake/handbrake force, traction/brake split, low-speed traction loss, upshifts, speed/turn caps and forward gear ratios. Restore owned changes without replacing a whole model's settings. | **Adapter implemented; gameplay gated by missing offline authority.** Eleven components, profiles, preview/apply and owned restoration remain fixture-tested; settings stay available. |
| Broader handling physics | Extend the same freedom to grip, suspension/damping, body roll and speed-sensitive response. | **Portable profile composition exists; native bindings are absent.** Complete wheel baselines and verified physical fields are still needed. |
| Exact ATM transactions | Enter the precise amount wanted, review it, confirm once or cancel, and retain game funds/fees/limits. | **Portable behavior implemented; awaiting binding.** Exact amounts, account checks and recorded pending operations exist; an uncertain outcome blocks automatic retry. No in-game bank transfer is exposed. |
| Parked rest | Choose a rest duration in a safely parked vehicle instead of following a forced timer. | **Portable behavior implemented; awaiting binding.** Plans, confirm/cancel, stationary/context checks, bounds and natural-time cooldowns exist. No native time jump is enabled. |
| Recovery and flexible saves | Connect rest to supported recovery effects and offer more convenient saving without skipping progression or interfering with missions. | **Planned; not implemented.** Rest planning does not currently heal, remove fatigue or create a game save. |
| Relationship and workout pacing | Adjust the pace of routine passive changes independently while preserving story-driven losses, rewards and requirements. | **Portable behavior implemented; awaiting binding.** Separately bounded settings scale confirmed passive changes over time; story and unidentified changes retain their original effect. |
| Hunger and fatigue pacing | Let players choose the pace of supported needs rather than adding compulsory survival timers. | **Portable behavior implemented; awaiting binding.** Independent attributed-policy channels exist; no game need stat or mechanic is assumed or invented. |
| Time pacing | Scale confirmed passive contributions with elapsed game time, and eventually give players a supported day-length preference. | **Contribution/time-scaling behavior is portable and implemented. Day-length control is planned, not implemented.** Neither changes the live game clock today. |
| Clothing/outfit shortcuts | Save a look, preview what would change, check owned/unlocked pieces and restore the toolkit's own temporary changes. | **Portable behavior implemented; awaiting binding.** Character/world-bound snapshots, saved presets, validation, differences and conditional restore exist. No native wardrobe shortcut is exposed. |
| Ergonomic controls | Choose chords/holds and remaps that respect focus, a fresh press and other reserved controls. | **Portable behavior implemented; awaiting interaction bindings.** Native handling uses the existing menu; broader game shortcuts and accessibility outcomes are not yet implemented/validated. |
| Owned weapon/loadout convenience | Protect already-owned equipment choices while leaving mission gear and unlock rules authoritative. | **Planned; not implemented.** No weapon grant, unlock or mission-equipment override is provided. |
| Travel, navigation and camera preferences | Make moving around and interacting more comfortable while preserving other map mods and critical cues. | **Planned; not implemented in the current native toolkit.** Scoped ownership and reversible APIs are required. |
| Fuel, shops, inventory and phone friction | Reduce repetition through supported preferences, filtering or grouping without changing prices, capacity or critical messages. | **Planned; not implemented.** Confirmed mechanics and protected/story-item attribution are required. |
| Replay/bookmark concepts | Keep useful non-progressing references through a supported facility. | **Planned; not implemented.** No progression skip, teleport or mission completion shortcut is included. |

## What is usable where

The **native plugin** exposes the handling menu and its own INI settings through
ViceHook 0.31.0. Use [the handling guide](native-handling.md) for adjustments,
safe restoration, installation and settings import/export. Cleanup can be deferred
until safely stopped in the same car; restore before leaving it, reloading or
starting an activity where stock handling is wanted.

The **offline Python tools** expose configuration, preset management and portable
behavior through a standalone CLI and reference host. Their JSON workspaces are
separate from the plugin's INI. They do not send these modules into the game.
See [usage](usage.md) and [configuration](configuration.md).

The older Lua display/bookmark add-on is a separate legacy artifact; it is not
required by the current native plugin or the basis of the wider toolkit vision.
For developers, [SDK coverage](sdk-coverage.md) identifies the exact operations
and guarantees still missing for each game binding.
