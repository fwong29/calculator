import unittest

from nspiremath.pdf import _body_size, _group_lines, _without_header
from nspiremath.textnorm import normalise


class TestNormalise(unittest.TestCase):
    def test_superscripts(self):
        self.assertEqual(normalise("x²"), "x^2")
        self.assertEqual(normalise("1/xᵖ"), "1/x^p")
        self.assertEqual(normalise("n³"), "n^3")
        self.assertEqual(normalise("2ⁿ"), "2^n")

    def test_subscripts(self):
        self.assertEqual(normalise("aₙ"), "a_n")
        self.assertEqual(normalise("b₁"), "b_1")
        self.assertEqual(normalise("Σaₙ"), "Σa_n")

    def test_multi_character_runs_get_brackets(self):
        self.assertEqual(normalise("xⁿ⁺¹"), "x^(n+1)")
        self.assertEqual(normalise("a₁₂"), "a_(12)")

    def test_fractions_and_punctuation(self):
        self.assertEqual(normalise("½∫r²"), "1/2∫r^2")
        self.assertEqual(normalise("−1 < r"), "-1 < r")
        self.assertEqual(normalise("x′"), "x'")
        self.assertEqual(normalise("“quoted”"), '"quoted"')

    def test_keeps_glyphs_the_handheld_has(self):
        keep = "∫∑∏√πθ∞≤≥" \
               "≠±·Σ"
        self.assertEqual(normalise(keep), keep)

    def test_empty(self):
        self.assertEqual(normalise(""), "")


def _ch(text, x0, top, size=12.0, width=6.0):
    return {"text": text, "x0": x0, "x1": x0 + width, "top": top,
            "bottom": top + size, "size": size}


def _line(words, x0, top, size=12.0):
    out = []
    x = x0
    for chunk in words:
        for c in chunk:
            out.append(_ch(c, x, top, size))
            x += 6.0
    return out


class TestLineGrouping(unittest.TestCase):
    def test_spaces_are_preserved(self):
        chars = _line(["two words"], 54.0, 100.0)
        lines = _group_lines(chars, [])
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["text"], "two words")

    def test_lines_split_by_vertical_position(self):
        chars = _line(["first"], 54.0, 100.0) + _line(["second"], 54.0, 118.0)
        lines = _group_lines(chars, [])
        self.assertEqual([l["text"] for l in lines], ["first", "second"])

    def test_table_region_excluded(self):
        chars = _line(["outside"], 54.0, 100.0) + _line(["inside"], 200.0, 300.0)
        lines = _group_lines(chars, [(190.0, 290.0, 400.0, 320.0)])
        self.assertEqual([l["text"] for l in lines], ["outside"])

    def test_x0_ignores_leading_spaces(self):
        chars = _line(["  indented"], 54.0, 100.0)
        lines = _group_lines(chars, [])
        self.assertEqual(lines[0]["x0"], 66.0)

    def test_superscript_folds_into_its_base_line(self):
        base = _line(["x = a + b"], 54.0, 100.0)
        sup = [_ch("2", 59.5, 96.0, size=9.0, width=4.0)]
        lines = _group_lines(base + sup, [])
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["text"], "x^2 = a + b")

    def test_multi_character_superscript_is_bracketed(self):
        base = _line(["value of x"], 54.0, 100.0)
        sup = [_ch("n", 114.0, 96.0, size=9.0, width=4.0),
               _ch("+", 118.0, 96.0, size=9.0, width=4.0),
               _ch("1", 122.0, 96.0, size=9.0, width=4.0)]
        lines = _group_lines(base + sup, [])
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["text"], "value of x^(n+1)")

    def test_subscript_folds_as_an_underscore(self):
        base = _line(["lim a"], 54.0, 100.0)
        sub = [_ch("n", 84.0, 108.0, size=9.0, width=4.0)]
        lines = _group_lines(base + sub, [])
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["text"], "lim a_n")

    def test_small_text_far_from_the_baseline_stays_its_own_line(self):
        # a genuinely smaller note, not a script: it must not be swallowed
        base = _line(["body text here"], 54.0, 100.0)
        note = _line(["a smaller note"], 54.0, 130.0, size=9.0)
        lines = _group_lines(base + note, [])
        self.assertEqual([l["text"] for l in lines],
                         ["body text here", "a smaller note"])

    def test_body_size_is_the_commonest(self):
        lines = [{"size": 16.5, "text": "Heading"},
                 {"size": 12.0, "text": "a much longer body line here"},
                 {"size": 12.0, "text": "another body line of text"}]
        self.assertEqual(_body_size(lines), 12.0)


class TestTableHeader(unittest.TestCase):
    def test_header_row_dropped(self):
        rows = [["Test", "Rule"],
                ["nth-term", "If lim a_n is not zero the series diverges, "
                             "and that is a long sentence"],
                ["Geometric", "Converges when the ratio is between minus one "
                              "and one, summing nicely"]]
        self.assertEqual(len(_without_header(rows)), 2)

    def test_short_table_kept(self):
        rows = [["a", "b"], ["c", "d"]]
        self.assertEqual(_without_header(rows), rows)

    def test_content_row_not_mistaken_for_header(self):
        rows = [["A long first cell that is clearly real content, not a label",
                 "x"],
                ["b", "y" * 50],
                ["c", "z" * 50]]
        self.assertEqual(len(_without_header(rows)), 3)


if __name__ == "__main__":
    unittest.main()
