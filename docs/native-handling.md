# Vehicle handling adapter

Targets public ViceHook **0.31.0**, pinned at `d6e64257c222e4eeddc9bcbf4688bb62fdeec48a`.
The original native plugin uses supported per-vehicle handling and menu APIs;
no game assets, engine layouts, SDK implementation or runtime binary are bundled.

**Current production status: settings/menu beta; gameplay calls are gated.** The
pinned SDK has no documented host report authorizing an offline story session.
`gameStoryKnown` identifies a known program layout; build/flow signals do not prove
offline mode. The production provider therefore returns unknown before any gameplay
native, vehicle read/write, entity tag or HUD effect. No player confirmation or INI
flag enables it. The original application/restore implementation below is retained
and tested with a typed authority supplied only by the authored harness.

## Install

There is no public binary release yet. A successful [CI run](https://github.com/ImPanick/leonida-qol-toolkit/actions)
has a `leonida-qol-native-beta-<commit>` artifact, available to signed-in GitHub users
for 30 days. Extract it, or build from source below. Put `LeonidaQoL.asi` beside
`ViceHook.dll` and `ViceMenu.asi` in the layer's mods folder, not the game directory.
For VIctory the documented path is `%LOCALAPPDATA%\victory\mods\LeonidaQoL.asi`;
other layers use their own [documented mods folder](https://github.com/0x000NULL/vicehook/blob/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/docs/INSTALL.md).
This is the SDK's loading layout; this project's live runner compatibility remains
unverified. Start the game or press Insert to reload plugins. Restore tuning before
each reload, update or uninstall.

## Controls and profiles

Open **ViceMenu → Plugins → Leonida QoL**. Enable **Vehicle handling**, choose a
profile and individual adjustments, then **Preview handling → Apply preview**.
Apply requires the exact previewed config and unchanged captured values in the
same safe parked car. Enter selects; Left/Right changes a choice or numeric slider.

Original/Balanced/Free Roam/Custom are editable starting points and never enable
handling. An explicit handling profile or individual override survives changing
the starting point. Stock retains captured values; Classic/Arcade, Balanced and
Realistic provide conservative numerical starting values. These names are design
goals, not measured driving feel or a complete physical simulation. Custom starts
from Stock. Every component has a switch, value and reset to the selected profile.
**Reset all** retains the starting point and returns handling to off.

**Overall change** scales the deviation from the captured baseline. Independent
mass-band scaling covers below 1200 kg, 1200–2200 kg and above 2200 kg; these are
measured mass bands, not guessed vehicle classes. The menu shows preset divergence.

| Component | Adjustment | Allowed composed values |
| --- | --- | --- |
| Mass | 75–125% of captured mass | 300–8000 kg |
| Steering lock | 60–140% | 0.10–1.40 radians |
| Brake/handbrake force | 50–150% independently | 0.01–5 |
| Front traction/brake bias | Separate ±1000 basis-point offsets | 0.10–0.90 |
| Low-speed traction loss | 50–150% | 0.01–5 |
| Upshift point | 75–125% | 0.25–1.35 |
| Turn-rate cap | 50–125% | 0.2–10 radians/second |
| Speed cap | 50–110% | 5–200 m/s |
| Forward gear ratios | 75–125% of each captured forward ratio | 0.01–20; reverse untouched |

Compositions outside bounds refuse instead of silently clamping. CVTs, unknown
gear layouts and unavailable selected fields refuse. Disable an unavailable
component to use the others. The native plugin does not implement grip, wheel
mass, suspension/damping/body roll or speed-sensitive steering curves; see
[exact SDK coverage](sdk-coverage.md). It never presents an AI speed estimate as
a physical driving change.

## Restore and coexistence

The baseline is the car's current measured values, including existing customization;
factory values are never invented. Updates use the first captured baseline,
preventing stacked multipliers. Only the current car is changed. An untagged car
receives the advisory SDK metadata tag `leonida_qol:handling` while settings are
held. Another owner refuses application; this is not an engine ownership transfer.
Restore compares each current value with the applied revision and preserves a
competing change. No model/file override or global handling reset is used.

Actions require the exact known story build, readable active free-roam story flow,
advancing game timer, no mission/save/death event block, alive/unwanted/noncombat
player, non-mission road car, driver seat and stopped speed. Unknown conditions
refuse. Disabling a component restores it independently. Disabling while moving
defers cleanup until safely stopped in the same car; return before tuning another.
An ambiguous write blocks replay until explicit reconciliation.
Mission/save/death/context transitions request restoration and prevent new tuning.
Existing settings remain until safe cleanup in the same car; they cannot be
instantaneously removed during an unsafe transition. Restore before entering a
story activity if stock mission handling is wanted. Cleanup never reapplies a profile.

SDK get/set calls run on the script thread without yielding. Comparison and an
advisory owner tag do not provide an atomic cross-plugin compare-and-set; an
uncooperative thread can race. Reload callbacks cannot wait or safely change an
absent/unsafe car. Restore before reload/uninstall. ViceHook itself resets handling
on plugin reload; that SDK-wide behavior is not a toolkit ownership guarantee.

## Settings and lifecycle

`LeonidaQoL.ini` is beside the loaded `ViceHook.dll`, in the stable mods folder;
the plugin's temporary reload copy is never the settings location. Missing or
invalid hook paths refuse initialization. Strict schema 1 rejects unknown keys,
versions and bounds without overwriting the file. Menu saves use a temporary file
and atomic replacement, refusing externally changed settings until **Reload
settings** adopts them. Deactivation still works when settings cannot be saved.

**Export settings** creates a fresh `LeonidaQoL.export.ini`, preserving an existing
export. Place an exported file at `LeonidaQoL.import.ini`, then use **Import
settings**. Import never applies tuning automatically. These INI files are separate
from Python JSON workspaces and the legacy Lua store. Update only the plugin with the game closed,
keeping settings. Uninstall after restoring, with the game closed: remove
`LeonidaQoL.asi`, retaining INI/exports if wanted. Native save files are never opened
by the toolkit; engine autosave behavior with active tuning is unverified.

Older experimental builds derived settings from their temporary loaded plugin path.
If you used one, preserve an existing `LeonidaQoL.ini` or export yourself and copy it
to the stable mods folder with the game closed. No temporary directories are scanned,
and no automatic migration or overwrite is performed.

## Build and evidence

Install a trusted MinGW-w64 x64 C++17 toolchain (Ubuntu:
`g++-mingw-w64-x86-64-posix`). From source:

```sh
python3 scripts/test_native.py
python3 scripts/build_native.py --fetch-sdk --sdk-dir /tmp/leonida-sdk --output /tmp/leonida-native/LeonidaQoL.asi
python3 scripts/audit_distribution.py native-dir /tmp/leonida-native
```

The build fetches four public SDK headers and their MIT notice at the pinned commit, validates
canonical SHA-256 hashes and every used native identifier, creates an import
library from documented export names, and checks x64 PE32+ output and imports.
No SDK DLL, game file or external runner is downloaded. Keep the generated
`NOTICE.md`, `LeonidaQoL.SDK-LICENSE.txt`, `CC-BY-4.0.txt` and the staged compiler
runtime legal texts with redistributed binaries. Compiled toolchain runtime
components retain their [upstream licenses/runtime exceptions](third-party.md);
project source is MIT.

The builder requires a new dedicated package directory and refuses an existing
destination. Its exact 11-file package contains only this project's ASI, original
MIT, scoped NOTICE, third-party summary, SDK MIT notice, five applicable legal
texts and a hash/import manifest. A bounded PE32+ parser and independent objdump
inspection check system/import provenance statically; the build never executes
the plugin or downloads ViceHook's runtime. Source, Lua and wheel archives have
separate allowlists and notice requirements.

CI builds against the actual SDK declarations and retains a beta artifact. Tests
compile the actual DLL entry point, script loop, SDK adapter and menu callbacks
against an original strict fixture, plus independent policy contracts. This proves
build/call paths, not live game behavior, driving feel, other-mod coexistence or
reload/crash recovery. Python and legacy Lua results are separate evidence.
Authorization fixtures include online, unknown, transition, unreported/invalid
epochs, missing capability and mid-call revocation. Each SDK boundary rechecks;
pending previews invalidate and owned cleanup waits for the same authorized session.
A new epoch never releases an old entity tag or restores into reused handles.
If unloading while unauthorized, cleanup remains deferred; no ownership mutation
is attempted to imitate successful restoration. SDK-wide reload cleanup is separate.

Authorized runtime acceptance needs repeatable stock/profile runs on the same
closed course: braking distance, launch/gearing, steering/stability and mass-band
feel; every switch/update/restore; mission/save/death and identity transitions;
another handling mod; update, uninstall and SDK reload. Record exact build,
course, controls and telemetry before claiming those outcomes.
