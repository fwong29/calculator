import os
import shutil
import subprocess
import tempfile
import unittest

from nspiremath import tns
from nspiremath._docxml import DOCUMENT_XML

# A plain-XML fixture for the packer/codec tests.  (The page builders emit
# TI's tokenised bytes instead -- see TestBuilders.)
SAMPLE_XML = (
    '<prob xmlns="urn:TI.Problem" ver="1.0" pbname=""><sym></sym>'
    '<card clay="0"><isDummyCard>0</isDummyCard><flag>0</flag>'
    '<wdgt ver="1.0"><sc:script version="512" id="0">'
    "<![CDATA[x = 1\nprint(x)\n]]>"
    "</sc:script></wdgt></card></prob>"
)


class TestPacking(unittest.TestCase):
    def test_pack_unpack_roundtrip(self):
        packed = tns.pack_xml(SAMPLE_XML)
        self.assertTrue(packed.startswith(tns.XML_MAGIC))
        self.assertEqual(tns.unpack_xml(packed), SAMPLE_XML)

    def test_closing_tags_are_compressed(self):
        packed = tns.pack_xml(SAMPLE_XML)
        self.assertNotIn(b"</prob>", packed)
        self.assertIn(b"\x0e", packed)

    def test_self_closing_rejected(self):
        with self.assertRaises(tns.TnsFormatError):
            tns.pack_xml('<prob xmlns="urn:TI.Problem"><sym/></prob>')

    def test_unbalanced_rejected(self):
        with self.assertRaises(tns.TnsFormatError):
            tns.pack_xml('<prob xmlns="urn:TI.Problem"><sym></sym>')

    def test_root_required(self):
        with self.assertRaises(tns.TnsFormatError):
            tns.pack_xml("<nope></nope>")

    def test_unicode_survives(self):
        glyphs = "\u222b\u2211\u220f\u221a\u03c0\u03b8\u2264\u221e\u212f\u2148"
        xml = SAMPLE_XML.replace("x = 1", "s = '" + glyphs + "'")
        self.assertEqual(tns.unpack_xml(tns.pack_xml(xml)), xml)

    def test_astral_plane(self):
        xml = SAMPLE_XML.replace("x = 1", "s = '\U0001d400'")
        self.assertEqual(tns.unpack_xml(tns.pack_xml(xml)), xml)

    def test_cdata_terminator_is_split(self):
        packed = tns.build_script_problem("a = 1 --]]> trailing\n")
        self.assertEqual(packed.count(b"<![CDATA["), 2)


class TestBuilders(unittest.TestCase):
    """The page builders must reproduce Luna's verified byte sequences."""

    def test_script_problem_uses_the_verified_header(self):
        from nspiremath._headers import LUA_FOOTER, LUA_HEADER
        out = tns.build_script_problem("x = 1\n")
        self.assertTrue(out.startswith(LUA_HEADER))
        self.assertTrue(out.endswith(LUA_FOOTER))
        self.assertIn(b"x = 1", out)

    def test_script_problem_keeps_utf8(self):
        out = tns.build_script_problem("s = '\u222b\u03c0'\n")
        self.assertIn("\u222b\u03c0".encode("utf-8"), out)

    def test_python_problem(self):
        out = tns.build_python_problem("notes.py")
        self.assertTrue(out.startswith(b"TIXC0100-1.0?>"))
        self.assertIn(b"notes.py", out)
        self.assertIn(b"TI.PythonEditor", out)

    def test_python_name_length_limit(self):
        with self.assertRaises(ValueError):
            tns.build_python_problem("x" * 241 + ".py")


class TestCrypto(unittest.TestCase):
    def test_doccrypt_is_self_inverse(self):
        data = bytes(range(256)) * 3
        self.assertEqual(tns.doccrypt(tns.doccrypt(data)), data)

    def test_known_magic(self):
        # the first plaintext block of every TI-encrypted member
        self.assertEqual(tns.doccrypt(tns.TIEN_HEADER)[:8],
                         b"SD_\xc1j\x01v\x06")


class TestContainer(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_write_then_read(self):
        p = os.path.join(self.dir, "a.tns")
        lua = 'function on.paint(gc)\n  gc:drawString("∫", 1, 1, "top")\nend\n'
        tns.write_lua_tns(p, lua)
        members = tns.read_tns(p)
        self.assertIn("Document.xml", members)
        self.assertIn("Problem1.xml", members)
        self.assertIn("sc:script", members["Problem1.xml"])
        self.assertIn("∫", members["Problem1.xml"])

    def test_python_tns(self):
        p = os.path.join(self.dir, "b.tns")
        tns.write_python_tns(p, "notes.py", "print('hi')\n")
        members = tns.read_tns(p)
        self.assertIn("notes.py", members)
        self.assertIn("TI.PythonEditor", members["Problem1.xml"])

    def test_document_xml_is_stored_verbatim(self):
        p = os.path.join(self.dir, "c.tns")
        tns.write_tns(p, [("Document.xml", DOCUMENT_XML),
                          ("Problem1.xml", SAMPLE_XML)])
        with open(p, "rb") as fh:
            raw = fh.read()
        self.assertIn(bytes(DOCUMENT_XML), raw)

    def test_container_magics(self):
        p = os.path.join(self.dir, "d.tns")
        tns.write_tns(p, [("Document.xml", DOCUMENT_XML),
                          ("Problem1.xml", SAMPLE_XML)])
        with open(p, "rb") as fh:
            raw = fh.read()
        self.assertTrue(raw.startswith(b"*TIMLP"))
        self.assertIn(b"PK\x01\x02", raw)
        self.assertIn(b"TIPD", raw)


class TestAgainstLuna(unittest.TestCase):
    """If Luna is installed, our writer must agree with it byte for byte."""

    def setUp(self):
        self.luna = (shutil.which("luna-nspire") or shutil.which("luna")
                     or os.environ.get("LUNA"))
        if not self.luna or not os.path.exists(self.luna or ""):
            self.skipTest("luna not installed")
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(getattr(self, "dir", ""), ignore_errors=True)

    def test_byte_identical(self):
        xml_path = os.path.join(self.dir, "Problem1.xml")
        with open(xml_path, "w", encoding="utf-8") as fh:
            fh.write(SAMPLE_XML)
        theirs = os.path.join(self.dir, "luna.tns")
        subprocess.run([self.luna, xml_path, theirs], check=True,
                       capture_output=True)
        mine = os.path.join(self.dir, "mine.tns")
        tns.write_tns(mine, [("Document.xml", DOCUMENT_XML),
                             ("Problem1.xml", SAMPLE_XML)])
        with open(theirs, "rb") as fh:
            a = fh.read()
        with open(mine, "rb") as fh:
            b = fh.read()
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
