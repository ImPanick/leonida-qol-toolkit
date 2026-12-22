# Configuration

Copy [default-config.json](default-config.json) into your own toolkit data folder
and edit that copy, or print defaults:

```sh
python3 -m leonida_qol config-defaults
python3 -m leonida_qol --config /path/to/settings.json status
```

All five feature switches are independently `false` by default. Enabling one
does not enable another, attach a host, or bypass its capability/context checks.
The normal CLI always has an unsupported native host. `demo` without a config
uses an explicitly enabled synthetic fixture; a supplied config is respected
and the scenario refuses if a required feature is disabled.

| Field | Meaning | Valid values |
| --- | --- | --- |
| `schema_version` | Configuration format | Integer `1` |
| `features.atm` | Exact ATM requests | JSON boolean |
| `features.relationships` | Passive relationship contribution scaling | JSON boolean |
| `features.workout` | Passive workout contribution scaling | JSON boolean |
| `features.rest` | Bounded parked-vehicle rest | JSON boolean |
| `features.outfits` | Capture/preview/temporary apply of presets | JSON boolean |
| `relationship_bps` | Relationship passive multiplier in basis points | Integer 2500–20000; default 10000 |
| `workout_bps` | Independent workout passive multiplier | Integer 2500–20000; default 10000 |
| `max_rest_minutes` | Per-request upper bound | Integer 15–480, multiple of 15; default 480 |

`10000` means normal 1.0 behavior, `5000` means 0.5, `2500` means 0.25,
and `20000` means 2.0. Zero is unavailable. Story and unknown-source losses
retain their baseline regardless of these settings. This policy supplies no
stat values, rewards, relationship targets or story overrides.

Unknown keys, duplicate JSON keys, unsupported versions, strings in place of
booleans, fractional multipliers and non-finite numbers are rejected. Configs
are limited to 64 KiB. Omitted recognized fields retain safe defaults.

Programmatic configuration is immutable. Close/restore an existing toolkit
instance before constructing one with a new config; no stats are rewritten when
a setting changes. Each trusted host remains responsible for its own native
baseline, persistent operation IDs and lifecycle recovery.
