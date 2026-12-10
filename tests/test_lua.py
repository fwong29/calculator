"""Syntax-check the generated Lua, if a liblua is available.

The handheld runs Lua 5.1 and the viewer sticks to 5.1-compatible syntax, so
any liblua will do for a parse check.
"""
import ctypes
import glob
import os
import unittest

from nspiremath.convert import convert_blocks, emit_lua
from nspiremath.extract import extract_text

HERE = os.path.dirname(os.path.abspath(__file__))
VIEWER = os.path.join(HERE, os.pardir, "nspiremath", "viewer.lua")

PATTERNS = [
    "/usr/lib/*/liblua5.*.so*",
    "/usr/lib/liblua5.*.so*",
    "/usr/local/lib/liblua5.*.so*",
    "/opt/homebrew/lib/liblua5.*.dylib",
    "/usr/local/lib/liblua5.*.dylib",
    "/opt/homebrew/lib/liblua.*.dylib",
]


def _load():
    for pat in PATTERNS:
        for path in sorted(glob.glob(pat)):
            try:
                lib = ctypes.CDLL(path)
                lib.luaL_newstate.restype = ctypes.c_void_p
                lib.luaL_loadstring.argtypes = [ctypes.c_void_p,
                                                ctypes.c_char_p]
                lib.luaL_loadstring.restype = ctypes.c_int
                lib.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                              ctypes.c_void_p]
                lib.lua_tolstring.restype = ctypes.c_char_p
                # make sure the symbols really are there
                lib.luaL_newstate
                lib.luaL_loadstring
                lib.lua_tolstring
                return lib
            except (OSError, AttributeError):
                continue
    return None


LIB = _load()


@unittest.skipIf(LIB is None, "no liblua available for a syntax check")
class TestLuaSyntax(unittest.TestCase):
    def check(self, source: bytes):
        state = LIB.luaL_newstate()
        rc = LIB.luaL_loadstring(state, source)
        if rc != 0:
            msg = LIB.lua_tolstring(state, -1, None)
            self.fail("Lua syntax error: %s"
                      % msg.decode("utf-8", "replace"))

    def test_viewer_template(self):
        with open(VIEWER, "rb") as fh:
            self.check(fh.read())

    def test_generated_document(self):
        src = ("# Heading\n"
               "Prose with $\\frac{1}{2}$ inline.\n"
               "\\int_0^1 x^2 dx\n"
               "\\sum_{n=1}^{\\infty} \\frac{1}{n^2}\n")
        res = convert_blocks(extract_text(src, is_text=True), title="T")
        self.check(emit_lua(res).encode("utf-8"))

    def test_hostile_content_is_escaped(self):
        nasty = ('a "quote" and back\\slash and ]]-- and \n'
                 "line2 with \u222b and \u03c0\n")
        res = convert_blocks(extract_text(nasty, is_text=True),
                             title='ti"tle\\')
        self.check(emit_lua(res).encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
