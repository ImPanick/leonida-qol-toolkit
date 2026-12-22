# Vehicle Handling Overhaul

This is portable profile composition and a synthetic read/apply/restore contract.
No actual GTA VI handling, native values, files, physics or driving feel have
been accessed or verified. Multipliers operate on adapter-defined integer units
from a verified baseline; they are not invented game constants.

The independent master switch is `features.handling=false`. Stock is the default
profile and preserves every supplied baseline exactly. Arcade, Balanced,
Realistic and Custom are editable starting points; their names describe intended
preferences, not measured realism or equivalence to an earlier GTA game.

```sh
python3 -m leonida_qol handling-profile --name arcade
python3 -m leonida_qol config preset --name original --handling arcade --output arcade-start.json
python3 -m leonida_qol --config arcade-start.json config set --path features.handling --value true --output handling-on.json
python3 -m leonida_qol --config handling-on.json config set --path handling_components.braking --value false --output no-brake-override.json
```

All eight components have independent switches and fine integer basis-point
values: steering response, speed sensitivity, grip/traction, braking, suspension,
damping, body roll and weight transfer. A false component switch keeps that
baseline value exactly. The master switch gates all runtime calls. A handling-only
configuration leaves every other gameplay feature off. Original/Stock can be fine
tuned through the editor and reverted through its selected starting point.

Each multiplier and per-class multiplier is 7500–12500 basis points. Their exact
combined ratio must remain within 0.75–1.25 before rounding. The final composed
settings must also fit every host-supplied minimum/maximum range. No silent clamp
or guessed unit conversion is used. At most 16 unique adapter-defined vehicle
classes can carry scales. Unknown classes/vehicles and missing or unverified
baseline/ownership fail closed.

`HandlingController.preview()` requires supported world/build/save schema,
character and generation-aware vehicle identity, a safe parked stationary context,
verified ranges and an explicit available ownership claim. A competing mod's
reservation refuses composition. Preview mutates nothing. `apply(id)` revalidates
context/baseline/ranges atomically and acquires one session-owned lease. No global
vehicle-class settings or game files are modified.

`restore()` and `disable()` restore only the matching vehicle's owned settings.
An external revision/change yields superseded and preserves it. Moving, mission,
online or temporarily selecting another vehicle defers cleanup. Return to the
original eligible vehicle before disabling. A retired world/entity generation
invalidates old ownership and never modifies the replacement. Lost apply/restore
responses require host reconciliation; the core cannot reconstruct a missing
native lease. Configuration reset does not replace this runtime cleanup step.

## Required real in-game acceptance, currently blocked

A legitimate supported adapter and exact build must precede any native claim.
Use a repeatable closed course with original game assets left in place, identical
vehicle/condition/weather/input, no mission or online context, and a recorded stock
baseline. Repeat each trial and compare stock, each single-component delta, then
composed profiles. Record supported API/build evidence and all ownership cleanup.

| Test | Measurements/acceptance |
| --- | --- |
| Steering and speed sensitivity | Matched low/high-speed step/slalom input; response timing, overshoot and controllability; no unexplained discontinuity |
| Grip/traction | Repeatable constant-radius/slalom course; loss/recovery behavior and stability without guaranteed grip exploits |
| Braking | Matched initial speeds and surface; stopping distance, straight-line stability and consistent release behavior |
| Suspension/damping/body roll | Matched bump and lane-change course; settling, oscillation, roll and recovery |
| Weight transfer | Matched acceleration/braking/turn transitions; bounded predictable response without entity instability |
| Per-class feel | Separately verified compact/sedan/sport/heavy/etc. adapter classes; no assumption that one physical baseline fits all |
| Reversion/coexistence | Master off equals stock; each disabled component unchanged; restore after unload/context change; competing-mod revisions preserved |

Native latency, frame cost, realism, braking distances and per-class feel remain
unmeasured. Synthetic correctness does not establish any of those outcomes.
