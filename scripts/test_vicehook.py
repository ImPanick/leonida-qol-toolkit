"""Compile Lua sources and execute the real game entry point against a strict SDK fixture."""
from __future__ import annotations

import argparse
import ctypes
import ctypes.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "game/vicehook/leonida_qol"


def run(mod: Path = MOD) -> None:
    mod = mod.absolute()
    for name in ("main.lua", "config.lua", "bindings.lua", "parking.lua"):
        if not (mod / name).is_file() or (mod / name).is_symlink():
            raise ValueError("Expected regular original Lua module files.")
    library = ctypes.util.find_library("lua5.4") or ctypes.util.find_library("lua54")
    if not library:
        raise RuntimeError("Lua 5.4 shared library required (Ubuntu: liblua5.4-0). Tests are not skipped.")
    lua = ctypes.CDLL(library)
    lua.luaL_newstate.restype = ctypes.c_void_p
    lua.luaL_openlibs.argtypes = [ctypes.c_void_p]
    lua.luaL_loadfilex.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
    lua.luaL_loadfilex.restype = ctypes.c_int
    lua.luaL_loadstring.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lua.luaL_loadstring.restype = ctypes.c_int
    lua.lua_pcallk.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ssize_t, ctypes.c_void_p]
    lua.lua_pcallk.restype = ctypes.c_int
    lua.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_size_t)]
    lua.lua_tolstring.restype = ctypes.c_char_p
    lua.lua_settop.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lua.lua_close.argtypes = [ctypes.c_void_p]
    state = lua.luaL_newstate()
    if not state:
        raise RuntimeError("Cannot allocate Lua state.")
    def check(code: int) -> None:
        if code:
            error = lua.lua_tolstring(state, -1, None)
            raise RuntimeError(error.decode("utf-8", errors="replace") if error else "Lua error")
    try:
        lua.luaL_openlibs(state)
        for path in sorted(mod.glob("*.lua")):
            check(lua.luaL_loadfilex(state, str(path).encode(), b"t"))
            lua.lua_settop(state, 0)
        # Fixed relative fixture paths avoid shell quoting or executing an external runner.
        import json
        bootstrap = ("assert(_VERSION == 'Lua 5.4'); arg={" + json.dumps(str(mod), ensure_ascii=False) + "}; dofile(" +
                     json.dumps(str(ROOT / "tests/vicehook/integration.lua"), ensure_ascii=False) + ")")
        check(lua.luaL_loadstring(state, bootstrap.encode()))
        check(lua.lua_pcallk(state, 0, 0, 0, 0, None))
    finally:
        lua.lua_close(state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod-root", type=Path, default=MOD, help="Original source folder or freshly extracted add-on folder")
    run(parser.parse_args().mod_root)
