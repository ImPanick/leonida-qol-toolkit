# Legacy Lua integration: developer evidence and compatibility

Production world reads/draws/markers are gated: the documented 0.16.0 host has no
offline-session authority. The default provider stays unknown. Settings and the
full legacy implementation remain; only the authored harness injects authority
for the evidence below. No player confirmation or store value enables gameplay.

This page records the separate 0.16 Lua display/bookmark adapter. The primary
gameplay increment is now the [0.31 native handling adapter](native-handling.md);
see [current exact SDK coverage](sdk-coverage.md) for the wider vision.

The original Lua adapter targets public ViceHook **0.16.0**, Lua API **2**,
pinned source commit `b0992801087c635fb814ad86db1603e0095e791e`.
References: [Lua API](https://github.com/0x000NULL/vicehook/blob/b0992801087c635fb814ad86db1603e0095e791e/docs/lua-api.md),
[native declarations](https://github.com/0x000NULL/vicehook/blob/b0992801087c635fb814ad86db1603e0095e791e/sdk/inc/natives.h),
[SDK release](https://github.com/0x000NULL/vicehook/releases/tag/v0.16.0).
No upstream implementation, generated native table or runtime binary is vendored.

## Implemented game-facing slice

`game/vicehook/leonida_qol/main.lua` is the actual loader entry point. It registers
the documented menu, frame, event and unload callbacks and uses the supported
`vh.store` namespace. The menu has independent clock, speed and parking switches,
Original/Balanced/Free Roam/Custom starting points, persistent explicit overrides,
units/format/size/corner/stationarity/limit settings and scoped/full reset.
All three switches default off; changing a starting point retains explicit choices.

- Clock: documented `CLOCK::GET_CLOCK_HOURS`/`GET_CLOCK_MINUTES`, optional 12/24-hour
  formatting and scoped overlay drawing. It does not change time.
- Speed: documented `PLAYER::PLAYER_PED_ID`,
  `PED::GET_VEHICLE_PED_IS_USING(ped,false)` and `ENTITY::GET_ENTITY_SPEED(vehicle)`,
  with km/h or mph display. No vehicle settings are changed.
- Parking places: supported `vh.marker_add(...,"friendly")`/`marker_remove`,
  `ENTITY::GET_ENTITY_COORDS(vehicle,true)`, driver/stopped/speed/alive/combat/wanted/
  mission-entity checks, `vh.flow_state`, autosave state and pause-aware game timer.
  Capture waits for stationarity and revalidates immediately before adding an owned
  position marker. Remembered places remain visible on foot or while driving when
  player/mission/save context is safe. It never spawns, teleports, repairs or changes a vehicle.

Only owned marker IDs are removed. Disabling hides markers while retaining local
parking records; explicit Forget removes those records. Reload/unload removes owned
resources, and the SDK also scopes markers to the mod. Duplicate captures within a
metre reuse a remembered place. Maximum eight records; lowering the limit preserves
existing records and limits new captures. Position markers remember a place, not a
live vehicle's later location. These bookmarks are mod-wide, not native-save-specific;
forget them explicitly when no longer useful. No other map mod's markers or global
waypoint is changed. Disable cleanup runs immediately even if the game timer is paused.

Reads are throttled to 250 ms while rendering is per frame. Native lookup is by
documented name and exact argument count only, with protected calls and typed/range
checks. Missing/faulting bindings fail closed for the affected operation. Unknown
settings/data versions are preserved. Storage or marker uncertainty blocks capture
instead of replaying an ambiguous creation. No default global hotkey is installed.
Mission/save/death events retain independent blocks until their matching end/spawn
event, even if a polled context temporarily reports clear. A missing event API hides
parking controls. A failed parking-data read does not disable the other modules.

## Bindings that remain unavailable

The existing Python core remains useful for policy, intent and configuration tests;
it is not a hidden in-process Python runner. Its config and this Lua adapter's
mod-scoped config are separate. No local server, memory scanner or proprietary bridge
is introduced. No full native `Runtime` capability is falsely advertised for it.

The reviewed SDK does not establish the toolkit's required atomic ATM transaction/
fees/context/idempotency contract; attributed passive relationship/workout/hunger/
fatigue events; unlocked complete wardrobe capture and owned restore; or verified
per-vehicle handling baseline/ranges/ownership/restore. Those mutations stay disabled.
Guide/inferred outfit names and a steering-bias setter alone are not substitutes.

Clock setters exist, but the reviewed 0.16.0 Lua surface lacks the complete independent
pause/cutscene/online/safe-time-advance context contract needed by the toolkit's rest
policy. A time setter is not promoted into a safe rest capability. The documented
offline-only host scope is not independent runtime-mode proof. No manual override
turns missing safety signals into authorization; rest remains disabled in this adapter.

## Build, fixture tests and release gate

```sh
python3 scripts/test_vicehook.py
python3 scripts/package_vicehook.py --output /path/outside/repository/leonida-qol-game.zip
python3 -m unittest discover -v
```

The Lua test requires a Lua 5.4 shared library (Ubuntu: `liblua5.4-0`). It syntax
compiles every Lua file and executes the actual main.lua in a strict original fixture,
checking menu actions, native names/arity, persistent options/markers, events/unload,
missing bindings, unsafe/changed context, corrupt/newer data, resource limits and
uncertain outcomes. The distribution ZIP contains original Lua sources, manifest and
MIT license only, under `scripts/leonida_qol`. The Python wheel is the offline tool;
it is not the game installation artifact.

No live game, ViceHook binary, runner or deployed mod was accessed for these tests.
Lua fixture success proves integration call paths,
not actual GTA VI or menu/runner compatibility. Authorized offline runtime testing is
still required: validate menu controls, clock/speed readings, mission/save/pursuit
refusal, parked capture, map coexistence, persistence and reload cleanup. Other
ViceHook versions and non-ViceMenu UI behavior are not claimed. Native mutation
features require further supported bindings and their own runtime acceptance first.
