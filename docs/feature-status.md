# Implemented features and blocked candidates

The [ViceHook add-on](vicehook-integration.md) implements optional game-clock and
vehicle-speed overlays plus owned parking-position bookmarks using the documented
0.16.0 SDK. All three switches start off. This entry point has fixture evidence;
live game compatibility is unverified.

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
