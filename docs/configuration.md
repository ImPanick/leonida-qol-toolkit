# Configuration and reversible starting points

Original, Balanced, Free Roam and Custom are editable starting points. Selecting
one never enables a gameplay module. Explicit user overrides win over later
starting-point selections; reset removes overrides relative to the selected
starting point. Settings are local files, untouched by package updates.

```sh
python3 -m leonida_qol config preset --name balanced --handling arcade --output starting.json
python3 -m leonida_qol --config starting.json config set --path features.handling --value true --output enabled.json
python3 -m leonida_qol --config enabled.json config set --path handling_profile.multipliers.grip --value 10750 --output tuned.json
python3 -m leonida_qol --config tuned.json config show
python3 -m leonida_qol --config tuned.json config reset --feature handling --output reverted.json
python3 -m leonida_qol --config tuned.json config reset --feature all --output reset.json
```

Output paths must be fresh files. Existing user files are preserved; write a new
version, review it and choose which file to use with `--config`. Every command
also prints its complete reviewable JSON. `config validate` checks an existing
file; `config export` and `config import --file path` round-trip settings and
selected starting points. CLI commands never apply game changes.

The version-1 configuration workspace stores selected policy/handling presets,
explicit setting overrides, derived divergence and effective configuration.
Imported effective previews must agree with their overrides. Flat configuration
schema 2 is also accepted. Legacy schema 1 reads with safe new defaults; outputs
are canonical schema 2. Unknown newer versions or keys refuse without overwriting.

| Setting | Bounds/default |
| --- | --- |
| `features.atm`, `relationships`, `workout`, `hunger`, `fatigue`, `rest`, `outfits`, `handling` | Independent JSON booleans; all false |
| `relationship_bps`, `workout_bps`, `hunger_bps`, `fatigue_bps` | Integer 2500–20000; default 10000 |
| Matching `*_time_bps` | Integer 2500–20000; default 10000 |
| Combined contribution × time scale | Must remain within 0.25–2.0; never silently clamped |
| `max_rest_minutes` | 15–480, multiple of 15; default 480 |
| `rest_cooldown_minutes` | 0–1440 natural game minutes after rest ends; default 30 |
| `rest_stationary_ms` | 5000–60000; default 5000 |
| `controls` | 0–32 explicit typed bindings; default empty |
| `handling_profile` | Stock/Arcade/Balanced/Realistic/Custom, bounded field/class multipliers |
| `handling_components.*` | Eight independent booleans; true defaults under the **off** master switch |

10000 basis points means 1.0. Balanced starts contribution scales at 0.75; Free
Roam starts at 0.5 with a 15-minute rest cooldown. Original/Custom start at normal
values. None starts a hunger/fatigue timer or invents a stat. Time scaling only
scales the supplied passive contribution's policy horizon; it does not change
the game clock or manufacture missed events. Story/unknown contributions retain
their baseline. Fractional results carry per channel.

`config reset --feature` supports atm, outfits, rest, relationships, workout,
hunger, fatigue, handling, controls, and all. Resetting handling restores its
selected handling starting point and component defaults, removes its explicit
master override, and preserves unrelated choices. Selecting a new preset retains
explicit overrides. Use full reset when you intend to remove them all.

Fine tuning is available through individual dotted paths, e.g.
`relationship_time_bps`, `handling_components.braking`, or
`handling_profile.multipliers.speed_sensitivity`. Editing a stock multiplier
creates a custom effective profile while retaining Stock as the selected starting
point; divergence is explicit. Component toggles never enable another module.

Bindings are explicit; none are installed globally. For example, set `controls`
to a JSON list containing:

```json
{"action":"confirm-atm","controls":["KeyE"],"contexts":["atm"],"device":"keyboard","hold_ms":500}
```

Use your chosen keyboard/controller identifiers. Chords support 1–3 controls,
0–5000 ms holds, explicit game/ATM/outfit contexts and keyboard/controller device
separation. Disjoint contexts may reuse controls; overlapping subset chords are
conflicts. `controls --reserved-file reservations.json` checks external claims.
Native input consumption and accessibility usability remain unverified.

Strict JSON rejects duplicate keys, non-finite values, ambiguous types and unknown
fields. Settings are limited to 64 KiB. Programmatic configs are immutable: close
and restore existing runtime leases before constructing a toolkit with new
settings. A configuration reset is not a native state restore. Use controller
restore/disable or `Toolkit.close()` for owned runtime contributions.
