# Build dependencies and notices

Project source is independently authored under the root MIT license.
That license covers original code/art only. The scoped root [NOTICE](https://github.com/ImPanick/leonida-qol-toolkit/blob/main/NOTICE.md)
identifies applicable SDK, NativeDB and compiled runtime terms; it must accompany
redistributions. ViceHook/ViceMenu are separately installed, never bundled.

The native build uses four separately fetched headers from
[ViceHook 0.31.0](https://github.com/0x000NULL/vicehook/tree/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/sdk/inc).
ViceHook's own SDK code uses its [MIT notice](https://github.com/0x000NULL/vicehook/blob/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/LICENSE)
is hash-pinned and copied beside the compiled plugin as
`LeonidaQoL.SDK-LICENSE.txt`. No SDK source/runtime binary or game content is
vendored in this source tree. SDK API symbols and signatures are references to
that public contract.

`natives.h` is generated from **GTA VI NativeDB**, whose contributors' database
rights use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The 13 native
names/IDs and wrapper references in the C++ bridge, plus the legacy 0.16.0 Lua
name subset, are selected/adapted from that public API. See NOTICE for the original
ScriptHook VI database pointer, commit `505c54a`, ViceHook derivation, credit and
change description. This does not grant Rockstar rights or relicense the original
policy implementation. `CC-BY-4.0.txt` accompanies compiled distributions.

The MinGW-w64 build statically links compiler runtime components. GCC's
[Runtime Library Exception](https://www.gnu.org/licenses/gcc-exception-3.1.html)
permits eligible compiled combinations with independent modules under their own
terms; see also [MinGW-w64 licensing](https://www.mingw-w64.org/license/).
Toolchain/runtime components retain their upstream copyrights and licenses.
Do not represent those components or Rockstar's assets as project-authored MIT code.
The exact reviewed legal texts and their upstream/version/hash inventory live in
`docs/licenses/` and `scripts/license_inventory.json`; the native staging step
copies and verifies them automatically. The Python wheel contains only original
portable Python code and its MIT/NOTICE metadata; it does not contain SDK headers
or statically linked native runtime components.
