# Implemented features and blocked candidates

Run `python3 -m leonida_qol features` for the current host's capability reasons.
All eight gameplay switches default off. Presets are configuration starting
points, never native support claims.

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

Blocked candidates are deliberately not implemented gameplay: travel/navigation
and HUD preferences need scoped ownership that preserves other map mods; weapon
loadouts require verified ownership/unlocks and protected mission gear; fuel needs
a confirmed supported mechanic; camera and interaction prompts need reversible
host APIs; shop convenience must preserve prices/capacity/economy/story rules;
replay/bookmarks must never skip progression. Inventory friction and phone grouping
need critical/story/protected-item attribution before any suppression or change.

No candidate creates/spawns/unlocks items, edits saves, bypasses progression,
changes a global map/HUD setting, drops a critical phone notification, or calls an
unverified native. Their dependency explanations are available in the CLI.
