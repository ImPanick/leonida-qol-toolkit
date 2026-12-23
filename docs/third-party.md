# Build dependencies and notices

Project source is independently authored under the root MIT license.

The native build uses four separately fetched headers from
[ViceHook 0.31.0](https://github.com/0x000NULL/vicehook/tree/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/sdk/inc).
Their [MIT notice](https://github.com/0x000NULL/vicehook/blob/d6e64257c222e4eeddc9bcbf4688bb62fdeec48a/LICENSE)
is hash-pinned and copied beside the compiled plugin as
`LeonidaQoL.SDK-LICENSE.txt`. No SDK source/runtime binary or game content is
vendored in this source tree. SDK API symbols and signatures are references to
that public contract.

The MinGW-w64 build statically links compiler runtime components. GCC's
[Runtime Library Exception](https://www.gnu.org/licenses/gcc-exception-3.1.html)
permits eligible compiled combinations with independent modules under their own
terms; see also [MinGW-w64 licensing](https://www.mingw-w64.org/license/).
Toolchain/runtime components retain their upstream copyrights and licenses.
Do not represent those components or Rockstar's assets as project-authored MIT code.
