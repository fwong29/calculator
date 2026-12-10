import unittest

from nspiremath.nspire import latex_to_nspire


def c(src, **kw):
    return latex_to_nspire(src, **kw)[0]


class TestExpressions(unittest.TestCase):
    CASES = [
        # polynomials and powers
        (r"x^2 + 3x - 5", "x^2+3x-5"),
        (r"x^{n+1}", "x^(n+1)"),
        (r"2^{-1}", "2^(-1)"),
        (r"x^{2^3}", "x^(2^3)"),
        # fractions
        (r"\frac{a+b}{c}", "(a+b)/c"),
        (r"\frac{1}{x}", "1/x"),
        (r"\frac{a}{b+c}", "a/(b+c)"),
        (r"\frac{1}{2}x", "(1/2)x"),
        (r"\dfrac{x}{y}", "x/y"),
        # roots
        (r"\sqrt{2}", "√(2)"),
        (r"\sqrt{x^2+y^2}", "√(x^2+y^2)"),
        (r"\sqrt[3]{8}", "root(8,3)"),
        # integrals
        (r"\int_0^1 x^2 \, dx", "∫(x^2,x,0,1)"),
        (r"\int_{a}^{b} \frac{1}{x} dx", "∫(1/x,x,a,b)"),
        (r"\int \sin(x) dx", "∫(sin(x),x)"),
        (r"\int_0^\pi \sin(t)dt", "∫(sin(t),t,0,π)"),
        # sums and products
        (r"\sum_{n=1}^{\infty} \frac{1}{n^2}", "∑(1/n^2,n,1,∞)"),
        (r"\sum_{k=0}^{N} k^2", "∑(k^2,k,0,N)"),
        (r"\prod_{k=1}^{N} k", "∏(k,k,1,N)"),
        # limits
        (r"\lim_{x \to 0} \frac{\sin x}{x}", "lim(sin(x)/x,x,0)"),
        (r"\lim_{n \to \infty} a", "lim(a,n,∞)"),
        # functions
        (r"\ln x", "ln(x)"),
        (r"\log_2 8", "log(8,2)"),
        (r"\sin^2\theta", "sin(θ)^2"),
        (r"\arctan(x)", "arctan(x)"),
        # relations and symbols
        (r"|x-3| \le 5", "abs(x-3)≤5"),
        (r"a \ne b", "a≠b"),
        (r"\alpha + \beta \cdot \pi", "α+β*π"),
        (r"x \pm y", "x±y"),
        # structures
        (r"\begin{bmatrix} 1 & 2 \\ 3 & 4 \end{bmatrix}", "[[1,2][3,4]]"),
        (r"\binom{n}{k}", "nCr(n,k)"),
        (r"\left( \frac{x}{y} \right)^2", "(x/y)^2"),
    ]

    def test_table(self):
        for src, want in self.CASES:
            with self.subTest(src=src):
                self.assertEqual(c(src), want)

    def test_euler_and_imaginary(self):
        self.assertEqual(c(r"e^{i\pi}", euler=True, imaginary=True),
                         "ℯ^(ⅈπ)")
        self.assertEqual(c(r"e^x"), "e^x")

    def test_quotient_next_to_factor_is_parenthesised(self):
        # TI-Nspire reads 1/2x as 1/(2x), so the half must be bracketed
        self.assertEqual(c(r"\frac{1}{2}x"), "(1/2)x")
        self.assertEqual(c(r"2\frac{a}{b}c"), "2(a/b)c")

    def test_no_double_parentheses(self):
        self.assertEqual(c(r"\sin(x)"), "sin(x)")
        self.assertEqual(c(r"\cos\left(x+1\right)"), "cos(x+1)")

    def test_warnings_are_raised(self):
        _, w = latex_to_nspire(r"\frac{d}{dx} x^3")
        self.assertTrue(any("derivative" in x for x in w))
        _, w = latex_to_nspire(r"a_1")
        self.assertTrue(any("subscript" in x for x in w))
        _, w = latex_to_nspire(r"\int x^2")
        self.assertTrue(any("differential" in x for x in w))

    def test_unknown_command_survives(self):
        out, w = latex_to_nspire(r"\foobar{x}")
        self.assertIn("foobar", out)
        self.assertTrue(w)

    def test_nary_stops_at_a_relation(self):
        # a sum binds tighter than '='
        self.assertEqual(c(r"\sum_{n=1}^{\infty} \frac{1}{n^2} "
                           r"= \frac{\pi^2}{6}"),
                         "\u2211(1/n^2,n,1,\u221e)=\u03c0^2/6")
        self.assertEqual(c(r"\int_0^1 x^2 dx = \frac{1}{3}"),
                         "\u222b(x^2,x,0,1)=1/3")
        self.assertEqual(c(r"\lim_{x \to 0} \frac{\sin x}{x} = 1"),
                         "lim(sin(x)/x,x,0)=1")
        self.assertEqual(c(r"\sum_{n=1}^{N} n \le N^2"),
                         "\u2211(n,n,1,N)\u2264N^2")

    def test_nary_keeps_additive_terms(self):
        self.assertEqual(c(r"\int x^2 + 1 \, dx"), "\u222b(x^2+1,x)")

    def test_empty(self):
        self.assertEqual(c(""), "")


if __name__ == "__main__":
    unittest.main()
