![Leonida QoL Toolkit — your pace, your rules, with original sunset highway and customization artwork](assets/banner.svg)

![Experimental beta](assets/status-experimental.svg) [![Automated offline CI checks](assets/status-ci.svg)](https://github.com/ImPanick/leonida-qol-toolkit/actions) [![Live runner compatibility is unverified](assets/status-compatibility.svg)](docs/compatibility.md) [![Requires ViceHook 0.31.0 and ViceMenu](assets/status-hook.svg)](docs/native-handling.md)

## What is it?

Shape GTA's driving and daily routines around the way you want to play.
Leonida QoL is a modular offline story-mode toolkit. **Handling beta; in-game
testing pending.** The wider toolkit is in development.

## What does it do?

- **Driving you can tune — beta.** Editable Stock, Classic/Arcade, Balanced,
  Realistic and Custom profiles, with independent steering, braking, gearing and
  mass adjustments, plus restoration when safe.
- **Presets that stay yours — beta.** Original, Balanced, Free Roam and Custom
  starting points. Keep individual toggles and values; reset or import/export
  settings without being locked into a mode.
- **Exact ATM amounts — in development.** Enter the amount you want, review it,
  confirm or cancel, with protection against repeating an uncertain transaction.
- **Rest and set the pace — in development.** Parked rest/recovery and adjustable
  hunger/fatigue, workout, relationship and time pacing that respects story rules.
- **Outfits without menu chores — in development.** Saved looks, quick clothing
  changes, owned-item checks and restoration of your own changes.
- **Fewer repeated inputs — in development.** Remappable shortcuts, key
  combinations and adjustable holds designed to respect your other controls.

[Full feature overview and current module status](docs/feature-overview.md).

## How to use it in the game?

Press **F4**, then open **Plugins → Leonida QoL**. Stop safely as the driver, enable
**Vehicle handling**, tune, then **Preview handling → Apply preview**. Enter selects;
Up/Down moves, Left/Right adjusts, Backspace returns. **Restore owned handling** returns the car's previous settings when safe.
The beta's game controls cover handling.

## How to install it?

**No public binary release yet.** [CI beta builds](https://github.com/ImPanick/leonida-qol-toolkit/actions)
require GitHub sign-in and are retained for 30 days; you can also [build from source](docs/native-handling.md).
With **ViceHook 0.31.0** and ViceMenu installed, put `LeonidaQoL.asi` in your layer's `mods/` folder, beside `ViceHook.dll` and `ViceMenu.asi`. Start the game or press **Insert** to reload plugins.
To uninstall, restore your tuning, close the game and remove `mods/LeonidaQoL.asi`. Keep `mods/LeonidaQoL.ini` for your settings. [Install paths and source build](docs/native-handling.md).
