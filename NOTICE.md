# Notices and attribution

Leonida QoL Toolkit is independently developed and unofficial. Copyright (c)
2026 ImPanick. Only the project's original code and artwork are offered under
the root [MIT license](LICENSE); that license does not relicense third-party
material or grant rights in any game, asset, trademark or executable.

## External ViceHook SDK

ViceHook and ViceMenu are separately installed prerequisites, never bundled by
this project. The native adapter targets ViceHook **0.31.0**, commit
`d6e64257c222e4eeddc9bcbf4688bb62fdeec48a`; the separate legacy Lua adapter targets
**0.16.0 / Lua API 2**. API names, signatures and identifiers are referenced from
those public contracts. No ViceHook implementation, loader or runtime is shipped.

The native build fetches four pinned SDK headers (`main.h`, `types.h`,
`nativecaller.h`, `natives.h`) outside the public source tree. ViceHook's own SDK
code is MIT; the applicable upstream copyright and permission notice accompanies
compiled distributions as `LeonidaQoL.SDK-LICENSE.txt`.

- SDK source: <https://github.com/0x000NULL/vicehook/tree/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/sdk/inc>
- SDK MIT notice: <https://github.com/0x000NULL/vicehook/blob/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/LICENSE>
- Upstream scope: [0.31.0 NOTICE](https://github.com/0x000NULL/vicehook/blob/v0.31.0/NOTICE.md) and [0.16.0 NOTICE](https://github.com/0x000NULL/vicehook/blob/v0.16.0/NOTICE.md).

## GTA VI NativeDB — CC BY 4.0

Credit: the **GTA VI NativeDB contributors**, as identified by ViceHook's upstream
notices. Its source was ScriptHook VI (`github.com/modpapi/scripthook-vi`, no longer
online), `nativedb/db/1794606036/native_table_full.json`, commit `505c54a`.
ViceHook preserves that database and generates `sdk/inc/natives.h` and its Lua
name/signature tables from it.

This project adapts a small subset into the 13-name/ID table and wrapper calls in
`game/native/sdk_bridge.hpp`, and documented native-name references in
`game/vicehook/leonida_qol/bindings.lua` and the original fixtures. The complete
database is not included. The binding selection, host safety checks and gameplay
logic are independently authored; any applicable NativeDB-derived material
retains **Creative Commons Attribution 4.0 International**, not the project MIT
license. Changes are selection, formatting, typed binding and validation against
the pinned generated SDK; no claim of NativeDB authorship is made.

- Source and derivation: <https://github.com/0x000NULL/vicehook/blob/v0.31.0/NOTICE.md#gta-vi-nativedb-cc-by-40>
- License: <https://creativecommons.org/licenses/by/4.0/> (legal text in
  `docs/licenses/CC-BY-4.0.txt`; beside the plugin in compiled packages).

This attribution covers only rights held by the database contributors. It is
not a Rockstar Games or Take-Two license, approval or endorsement.

## Compiled toolchain components

The MinGW-w64 build statically links eligible GCC/libstdc++ and MinGW-w64 runtime
components. They retain their own copyrights and terms, including the GCC
Runtime Library Exception 3.1 and the applicable MinGW-w64/winpthreads notices.
Their reviewed legal texts are in `docs/licenses/` and accompany compiled
packages under the same filenames. See [build dependency scope](https://github.com/ImPanick/leonida-qol-toolkit/blob/main/docs/third-party.md)
and `scripts/license_inventory.json` for exact sources and integrity pins.
No compiler executable or runtime DLL is distributed.

## Game rights and distribution scope

Rockstar Games and Take-Two retain their respective rights. This project is not
affiliated with or endorsed by either. Authorized offline single-player use only;
no game files, proprietary or leaked material, runtime loaders, DRM bypasses,
anti-cheat circumvention tools or online features are distributed. Original
artwork contains no game screenshots, characters, logos or proprietary fonts.
These notices and package checks do not establish immunity from legal claims.
