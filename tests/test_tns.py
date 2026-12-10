import os
import shutil
import subprocess
import tempfile
import unittest

from nspiremath import tns
from nspiremath._docxml import DOCUMENT_XML

SAMPLE_XML = tns.build_script_problem("x = 1\nprint(x)\n")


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
        glyphs = "∫∑∏√πθ≤∞ℯⅈ"
        xml = tns.build_script_problem('s = "%s"\n' % glyphs)
        self.assertEqual(tns.unpack_xml(tns.pack_xml(xml)), xml)

    def test_astral_plane(self):
        xml = tns.build_script_problem('s = "\U0001d400"\n')
        self.assertEqual(tns.unpack_xml(tns.pack_xml(xml)), xml)

    def test_cdata_terminator_is_split(self):
        xml = tns.build_script_problem("a = 1 --]]> trailing\n")
        self.assertEqual(xml.count("<![CDATA["), 2)
        self.assertEqual(tns.unpack_xml(tns.pack_xml(xml)), xml)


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
        self.assertIn("urn:TI.ScriptApp", members["Problem1.xml"])
        self.assertIn("∫", members["Problem1.xml"])

    def test_python_tns(self):
        p = os.path.join(self.dir, "b.tns")
        tns.write_python_tns(p, "notes.py", "print('hi')\n")
        members = tns.read_tns(p)
        self.assertIn("notes.py", members)
        self.assertIn("urn:TI.PythonEditor", members["Problem1.xml"])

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
