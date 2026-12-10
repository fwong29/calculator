import os
import subprocess
import sys
import tempfile
import unittest

from nspiremath.convert import convert_blocks, emit_lua, emit_python, emit_text
from nspiremath.extract import extract_text, split_inline_math

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, os.pardir, "examples", "sample.docx")


class TestInlineSplit(unittest.TestCase):
    def test_dollar(self):
        segs = split_inline_math(r"area is $x^2$ here")
        self.assertEqual(segs, [("text", "area is "), ("math", "x^2"),
                                ("text", " here")])

    def test_paren_form(self):
        segs = split_inline_math(r"\(a+b\) done")
        self.assertEqual(segs[0], ("math", "a+b"))

    def test_display(self):
        segs = split_inline_math(r"$$\int_0^1 x dx$$")
        self.assertEqual(segs[0], ("math", r"\int_0^1 x dx"))

    def test_no_math(self):
        self.assertEqual(split_inline_math("plain words"),
                         [("text", "plain words")])


class TestTextExtraction(unittest.TestCase):
    def test_headings(self):
        blocks = extract_text("# Title\nsome words\n", is_text=True)
        self.assertEqual(blocks[0].kind, "heading")
        self.assertEqual(blocks[0].segments, [("text", "Title")])

    def test_latex_section(self):
        blocks = extract_text(r"\section{Limits}" + "\n", is_text=True)
        self.assertEqual(blocks[0].kind, "heading")

    def test_mathy_line_detected(self):
        blocks = extract_text(r"\int_0^1 x^2 dx" + "\n", is_text=True)
        self.assertEqual(blocks[0].segments[0][0], "math")

    def test_prose_stays_prose(self):
        blocks = extract_text("just a sentence here\n", is_text=True)
        self.assertEqual(blocks[0].segments[0][0], "text")

    def test_all_math_forces_math(self):
        blocks = extract_text("abc\n", is_text=True, all_math=True)
        self.assertEqual(blocks[0].segments[0][0], "math")

    def test_preamble_dropped(self):
        blocks = extract_text("\\documentclass{article}\n\\usepackage{amsmath}\n"
                              "real content\n", is_text=True)
        texts = [s[1] for b in blocks for s in b.segments]
        self.assertNotIn("\\documentclass{article}", texts)


class TestDocx(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(SAMPLE):
            subprocess.run([sys.executable,
                            os.path.join(HERE, os.pardir, "examples",
                                         "make_sample_docx.py")],
                           check=True, capture_output=True)
        from nspiremath.extract import extract_docx
        cls.res = convert_blocks(extract_docx(SAMPLE), title="Sample")

    def test_expressions(self):
        got = [n for _, n in self.res.expressions]
        self.assertIn("\u222b(x^2,x,0,1)", got)
        self.assertIn("\u2211(1/n^2,n,1,\u221e)", got)
        self.assertIn("\u220f(k,k,1,N)", got)
        self.assertIn("\u221a(x^2+y^2)", got)
        self.assertIn("root(8,3)", got)
        self.assertIn("lim(sin(x)/x,x,0)", got)
        self.assertIn("[[1,2][3,4]]", got)

    def test_headings_survive(self):
        heads = [l.text for l in self.res.lines if l.kind == "heading"]
        self.assertIn("Definite integrals", heads)

    def test_inline_math_keeps_prose(self):
        joined = "\n".join(l.text for l in self.res.lines)
        self.assertIn("The area under the parabola between 0 and 1 is "
                      "\u222b(x^2,x,0,1)", joined)

    def test_emitters_produce_output(self):
        self.assertIn("\u222b(x^2,x,0,1)", emit_text(self.res))
        lua = emit_lua(self.res)
        self.assertIn("DOC.LINES", lua)
        self.assertNotIn("--[[NSPIRE_MATH_DATA]]", lua)
        self.assertIn("\u222b(x^2,x,0,1)", lua)
        self.assertIn("NOTES", emit_python(self.res))

    def test_lua_quoting_is_safe(self):
        res = convert_blocks(extract_text('a "quoted" back\\slash\n',
                                          is_text=True))
        lua = emit_lua(res)
        self.assertIn('\\"quoted\\"', lua)
        self.assertIn("back\\\\slash", lua)


class TestCliEndToEnd(unittest.TestCase):
    def test_convert_writes_files(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "notes.tex")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("\\section{Test}\nThe value $\\frac{1}{2}$ matters.\n"
                         "\\int_0^1 x^2 dx\n")
            from nspiremath.cli import main
            rc = main(["convert", src, "-o", d, "--emit", "all"])
            self.assertEqual(rc, 0)
            for ext in (".tns", ".nspire.txt", ".py", ".report.md"):
                self.assertTrue(os.path.exists(os.path.join(d, "notes" + ext)),
                                ext)
            from nspiremath.tns import read_tns
            members = read_tns(os.path.join(d, "notes.tns"))
            self.assertIn("\u222b(x^2,x,0,1)", members["Problem1.xml"])

    def test_does_not_overwrite_a_txt_input(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "mynotes.txt")
            original = "\\int_0^1 x^2 dx\n"
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(original)
            from nspiremath.cli import main
            self.assertEqual(main(["convert", src, "-o", d, "--emit", "all"]), 0)
            with open(src, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), original)
            self.assertTrue(os.path.exists(
                os.path.join(d, "mynotes.nspire.txt")))

    def test_refuses_to_clobber_the_input(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "x.tns")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("\\sqrt{2}\n")
            from nspiremath.cli import main
            with self.assertRaises(SystemExit):
                main(["convert", src, "-o", d, "-n", "x", "--emit", "tns"])

    def test_stdin_input(self):
        import io
        from nspiremath.cli import main
        with tempfile.TemporaryDirectory() as d:
            old = sys.stdin
            sys.stdin = io.StringIO("\\int_0^1 x^2 dx\nplain words\n")
            try:
                rc = main(["convert", "-", "-o", d, "--emit", "tns,text"])
            finally:
                sys.stdin = old
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(os.path.join(d, "notes.tns")))
            with open(os.path.join(d, "notes.nspire.txt"),
                      encoding="utf-8") as fh:
                self.assertIn("\u222b(x^2,x,0,1)", fh.read())

    def test_expr_command(self):
        from nspiremath.cli import main
        self.assertEqual(main(["expr", r"\sqrt{2}"]), 0)


if __name__ == "__main__":
    unittest.main()
