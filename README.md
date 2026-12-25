## What is it?

Leonida QoL is a modular offline story-mode toolkit. **Settings beta; gameplay
changes await a supported offline-session check.** In-game validation is pending.

## What does it do?

Editable Stock, Classic/Arcade, Balanced, Realistic and Custom handling profiles,
with independent mass, steering, braking, traction split, upshifts, caps and gear
adjustments. The guarded per-car application and owned restoration code remains;
settings, per-component resets and import/export stay available.
[Wider toolkit vision and module status](docs/feature-overview.md).

## How to use it in the game?

Press **F4**, then open **Plugins → Leonida QoL** to edit profiles and values.
Up/Down moves, Enter selects, Left/Right adjusts, Backspace returns.
**Preview, Apply and Restore stay gated until the host can verify an offline story session.**

## How to install it?

**No public binary release yet.** A passing [Actions run](https://github.com/ImPanick/leonida-qol-toolkit/actions)
has a CI beta artifact (GitHub sign-in required; retained for 30 days), or
[build from source](docs/native-handling.md). With **ViceHook 0.31.0** and ViceMenu
installed separately, put `LeonidaQoL.asi` in your layer's `mods/` folder beside
`ViceHook.dll` and `ViceMenu.asi`. Start the game or press Insert to reload plugins.
Uninstall with the game closed: remove `mods/LeonidaQoL.asi`; keep `mods/LeonidaQoL.ini`
for settings. Restore an older beta's active tuning before updating.

> **Legal:** Independently developed, unofficial mod for authorized offline single-player use only. Original project code is [MIT-licensed](LICENSE). ViceHook is a separately installed prerequisite; no game files, proprietary assets, loaders or circumvention tools are distributed. Rockstar Games and Take-Two retain their respective rights; no affiliation or endorsement. See [NOTICE.md](NOTICE.md) for third-party attribution.
