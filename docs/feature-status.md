# Implemented features and blocked candidates

Production gameplay reads/effects are gated pending a supported host report of
offline story mode and session epoch; neither pinned SDK exposes that authority.
The complete handling/Lua implementations remain, with settings and portable
workflows retained. See [the exact binding gap](sdk-coverage.md).

See the [player-facing feature overview](feature-overview.md) for the full vision
and clear SDK/portable/planned labels. This page describes the portable host's
capability catalogue and its technical dependencies.

The [native handling adapter](native-handling.md) targets ViceHook 0.31.0 and
implements eleven independently configurable per-car components with presets,
readback/owner checks and restoration. Its build and fixtures are separate from
live game acceptance. [SDK coverage](sdk-coverage.md) names the exact remaining
bindings for the rest of the vision. Handling defaults off.

The older [0.16 Lua display add-on](vicehook-integration.md) remains in source as
a separate legacy artifact; it is not needed by native handling.

Run `python3 -m leonida_qol features` for the separate Python host's capability
reasons. Its eight policy switches default off. The table below describes that
portable core; its mutation logic is not bound into the Lua add-on.

| Area | Implemented now | Requires a real supported runtime |
| --- | --- | --- |
| ATM | Exact offline intents, durable CAS/receipts, one-shot core request | Actual transaction units/fees, durable host idempotency and reconciliation |
| Relationship/fitness | Bounded attributed passive-contribution/time scaling | Confirmed mechanics and source-attributed hooks |
| Hunger/fatigue | Same opt-in policy streams, no forced timers/stats | Proof these mechanics exist and expose supported hooks |
| Save/rest | Parked-rest plans, bounds, cooldown and context checks | Time advance; flexible saves/checkpoints remain candidates |
| Outfits | Snapshots, complete unlocked-item validation, owned restore | Native capture/unlock/apply/lease semantics |
| Handling | Bounded profiles/components/classes and owned restore | Verified settings/telemetry/ownership and controlled-course tests |
| Accessibility/controls | Caller-driven chords/holds, conflict/remap/focus policy | Accessible native UI, safe input consumption, controller usability |
| Data/config/events | Local SQLite/JSON, presets/overrides/reset, bounded deltas/events | Exact native identity/build/save guarantees |

Further travel/navigation and global HUD preferences need scoped ownership that
preserves other map mods; the implemented overlay/parking slice changes neither
global HUD preferences nor waypoints. Weapon
loadouts require verified ownership/unlocks and protected mission gear; fuel needs
a confirmed supported mechanic; camera and interaction prompts need reversible
host APIs; shop convenience must preserve prices/capacity/economy/story rules;
replay/bookmarks must never skip progression. Inventory friction and phone grouping
need critical/story/protected-item attribution before any suppression or change.

No candidate creates/spawns/unlocks items, edits saves, bypasses progression,
changes a global map/HUD setting, drops a critical phone notification, or calls an
unverified native. Their dependency explanations are available in the CLI.
