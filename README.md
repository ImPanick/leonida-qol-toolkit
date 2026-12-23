## What is it?

Leonida QoL is an open-source modular toolkit for making offline story-mode play more personal
and less repetitive: how your car feels, how everyday routines progress, and how
much repeated input simple interactions need. Choose the changes you want and
keep control over their settings. The project is in beta; live game validation is pending.

## What does it do?

**Implemented SDK adapter**

- **Make driving your own:** editable Stock, Classic/Arcade, Balanced, Realistic
  and Custom handling profiles. Adjust one car's mass, steering, braking, traction
  split, upshift point, speed/turn limits and forward gear ratios independently, with captured baselines
  and conflict-aware restoration when safe.
- **Presets without locked modes:** Original, Balanced, Free Roam and Custom are
  starting points. Keep individual overrides, toggle components, fine-tune values,
  reset one feature or everything, and import/export settings. Handling starts off.

**Portable behavior implemented — awaiting game bindings**

- **Exact ATM transactions:** precise amounts, preview/confirm/cancel, balance and
  limit checks, and protection against repeating an uncertain transaction.
- **Parked rest:** chosen durations, stationarity/context checks, confirmation and
  cooldowns; the game-side time advance is still unbound.
- **Needs, workout, relationship and time pacing:** independent scaling policies
  for confirmed passive changes, preserving scripted story contributions.
- **Clothing and interaction shortcuts:** outfit presets, snapshots, owned-item
  validation and restore logic; chords, holds and conflict-aware control remaps.
  These behaviors are available in the offline core, not as game controls yet.

**Planned extensions:** recovery effects, flexible saving, day-length control,
owned weapon/loadout convenience, and supported travel, camera, fuel, shop and
notification preferences. See the [full feature overview and module status](docs/feature-overview.md).

## How to use it in the game?

Open **ViceMenu → Plugins → Leonida QoL**. Stop safely as the driver, enable **Vehicle
handling**, choose your tuning, then **Preview handling → Apply preview**. Enter selects;
Left/Right adjusts. **Restore owned handling** returns captured values when safe.
The modules awaiting bindings have no in-game controls yet; the
[offline tools guide](docs/usage.md) covers their standalone configuration and behavior.

## How to install it?

With **ViceHook 0.31.0** and ViceMenu installed, download the native beta artifact from a
passing [Actions run](https://github.com/ImPanick/leonida-qol-toolkit/actions), or
[build from source](docs/native-handling.md). Copy `LeonidaQoL.asi` into `mods`, then reload plugins.
To uninstall, restore your tuning, close the game and remove that file. Keep `LeonidaQoL.ini` for your settings.
