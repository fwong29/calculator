"""Render the LaTeX AST as TI-Nspire input syntax."""

from __future__ import annotations

from typing import List, Optional, Tuple

from . import latexparse as L
from .symbols import EULER, IMAGINARY, SQRT

REL, ADD, MUL, POW, ATOM = 0, 1, 2, 4, 5
_KIND_PREC = {"rel": REL, "add": ADD, "mul": MUL, "atom": ATOM}


def flatten_text(node) -> str:
    if node is None:
        return ""
    if isinstance(node, L.Lit):
        return node.text
    if isinstance(node, L.Row):
        return "".join(flatten_text(i) for i in node.items)
    if isinstance(node, L.Space):
        return ""
    if isinstance(node, L.Unknown):
        return node.src
    if isinstance(node, L.Delim):
        return flatten_text(node.body)
    return ""


def _paren(text: str, prec: int, need: int) -> str:
    return text if prec >= need else "(" + text + ")"


def _is_wrapped(s: str) -> bool:
    """True if s is a single parenthesised group, e.g. '(x+1)'."""
    if len(s) < 2 or not s.startswith("(") or not s.endswith(")"):
        return False
    depth = 0
    for i, c in enumerate(s):
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i == len(s) - 1
    return False


def _split_top(s: str, sep: str) -> Optional[Tuple[str, str]]:
    """Split on the first `sep` that sits at bracket depth zero."""
    depth = 0
    for i, c in enumerate(s):
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == sep and depth == 0:
            return s[:i], s[i + len(sep):]
    return None


class Renderer:
    def __init__(self, euler: bool = False, imaginary: bool = False):
        self.warnings: List[str] = []
        self.euler = euler
        self.imaginary = imaginary

    def warn(self, msg: str) -> None:
        if msg not in self.warnings:
            self.warnings.append(msg)

    # --- public
    def render(self, node) -> str:
        text, _ = self.r(node)
        return text

    # --- dispatch
    def r(self, node) -> Tuple[str, int]:
        if node is None:
            return "", ATOM
        meth = getattr(self, "r_" + type(node).__name__, None)
        if meth is None:
            return "", ATOM
        return meth(node)

    def r_Lit(self, n: L.Lit) -> Tuple[str, int]:
        t = n.text
        if t == "e":
            if self.euler:
                t = EULER
            else:
                self.warn("the letter 'e' was kept as a variable; Euler's "
                          "number is a separate TI-Nspire symbol (ctrl-e) -- "
                          "use --euler to convert it")
        if t == "i":
            if self.imaginary:
                t = IMAGINARY
            else:
                self.warn("the letter 'i' was kept as a variable; the "
                          "imaginary unit is a separate TI-Nspire symbol "
                          "(ctrl-i) -- use --imaginary to convert it")
        return t, _KIND_PREC.get(n.kind, ATOM)

    def r_Space(self, n) -> Tuple[str, int]:
        return "", ATOM

    def r_Unknown(self, n: L.Unknown) -> Tuple[str, int]:
        return n.src, ATOM

    def r_Delim(self, n: L.Delim) -> Tuple[str, int]:
        body, _ = self.r(n.body)
        if n.open == "{":
            self.warn("brace delimiters have no TI-Nspire meaning; "
                      "rendered as parentheses")
        return "(" + body + ")", ATOM

    def r_Row(self, n: L.Row) -> Tuple[str, int]:
        items = [i for i in n.items if not isinstance(i, L.Space)]
        if not items:
            return "", ATOM

        parts: List[str] = []
        precs: List[int] = []
        isop: List[bool] = []
        k = 0
        while k < len(items):
            it = items[k]
            # d/dx applied to the rest of the row
            dv = self._deriv_var(it)
            if dv is not None:
                rest = L.Row(items[k + 1:])
                inner, _ = self.r(rest)
                if not inner:
                    inner = "f(%s)" % dv
                self.warn(
                    "a derivative (d/d%s) was written as 'd/d%s(...)', which "
                    "TI-Nspire cannot type directly -- re-enter it with the "
                    "derivative template (Calculus > Derivative)" % (dv, dv))
                parts.append("d/d%s(%s)" % (dv, inner))
                precs.append(ATOM)
                isop.append(False)
                k = len(items)
                break
            txt, p = self.r(it)
            if txt:
                parts.append(txt)
                precs.append(p)
                isop.append(isinstance(it, L.Lit) and
                            it.kind in ("add", "rel", "mul"))
            k += 1

        if not parts:
            return "", ATOM
        if len(parts) == 1:
            return parts[0], precs[0]

        # A quotient written next to another factor is ambiguous: TI-Nspire
        # reads 1/2x as 1/(2x), so emit (1/2)x instead.
        for i, pr in enumerate(precs):
            if isop[i] or pr != MUL:
                continue
            left = i > 0 and not isop[i - 1]
            right = i + 1 < len(parts) and not isop[i + 1]
            if left or right:
                parts[i] = "(" + parts[i] + ")"
                precs[i] = ATOM

        text = "".join(parts)
        low = min(precs)
        # juxtaposition is implicit multiplication
        return text, min(low, MUL) if low >= MUL else low

    def _deriv_var(self, node) -> Optional[str]:
        if not isinstance(node, L.Frac):
            return None
        num = flatten_text(node.num)
        den = flatten_text(node.den)
        if num in ("d", "∂") and len(den) >= 2 and den[0] == num:
            return den[1:]
        return None

    def r_Frac(self, n: L.Frac) -> Tuple[str, int]:
        a, pa = self.r(n.num)
        b, pb = self.r(n.den)
        if not a:
            a = "1"
            pa = ATOM
        return _paren(a, pa, MUL) + "/" + _paren(b, pb, POW), MUL

    def r_Root(self, n: L.Root) -> Tuple[str, int]:
        rad, _ = self.r(n.rad)
        if n.deg is None:
            return SQRT + "(" + rad + ")", ATOM
        deg, _ = self.r(n.deg)
        return "root(" + rad + "," + deg + ")", ATOM

    def r_Sup(self, n: L.Sup) -> Tuple[str, int]:
        base, pb = self.r(n.base)
        exp, pe = self.r(n.exp)
        if exp == "":
            return base, pb
        b = _paren(base, pb, ATOM)
        e = exp if (len(exp) == 1 and (exp.isalnum())) else "(" + exp + ")"
        return b + "^" + e, POW

    def r_Sub(self, n: L.Sub) -> Tuple[str, int]:
        base, pb = self.r(n.base)
        idx, _ = self.r(n.idx)
        if idx == "":
            return base, pb
        if idx.isalnum():
            self.warn("subscripts were folded into the variable name "
                      "(%s%s); TI-Nspire has no plain-text subscript"
                      % (base, idx))
            return base + idx, ATOM
        self.warn("complex subscript %r could not be converted faithfully"
                  % idx)
        return base + "_" + "(" + idx + ")", ATOM

    def r_Call(self, n: L.Call) -> Tuple[str, int]:
        args = [self.r(a)[0] for a in n.args]
        args = [a for a in args if a != ""]
        if n.raw:
            inner = args[0] if args else ""
            if _is_wrapped(inner):
                return n.name + inner, POW
            return n.name + "(" + inner + ")", POW
        if not args:
            return n.name + "()", ATOM
        if len(args) == 1 and _is_wrapped(args[0]):
            return n.name + args[0], ATOM
        return n.name + "(" + ",".join(args) + ")", ATOM

    def r_Matrix(self, n: L.Matrix) -> Tuple[str, int]:
        if getattr(n, "align", False):
            lines = []
            for row in n.rows:
                lines.append("".join(self.r(c)[0] for c in row))
            return "\n".join(l for l in lines if l), ATOM
        rows = []
        for row in n.rows:
            cells = [self.r(c)[0] for c in row]
            rows.append("[" + ",".join(cells) + "]")
        return "[" + "".join(rows) + "]", ATOM

    def r_Nary(self, n: L.Nary) -> Tuple[str, int]:
        if n.op == "lim":
            return self._lim(n)
        if n.op in ("sum", "prod"):
            return self._sum(n)
        return self._int(n)

    # --- n-ary helpers
    def _int(self, n: L.Nary) -> Tuple[str, int]:
        if n.op in ("iint", "iiint"):
            self.warn("multiple integrals are emitted as nested single "
                      "integrals; check the variables and limits")
        if n.op == "oint":
            self.warn("contour integral has no TI-Nspire equivalent; "
                      "emitted as a definite integral")
        body = n.body if isinstance(n.body, L.Row) else L.Row([n.body])
        items, var = self._split_differential(list(body.items))
        if var is None:
            var = "x"
            self.warn("no differential (dx) found in an integral; "
                      "assumed the variable is x")
        inner, _ = self.r(L.Row(items))
        if not inner:
            inner = "1"
        lo, _ = self.r(n.lo) if n.lo is not None else ("", ATOM)
        hi, _ = self.r(n.hi) if n.hi is not None else ("", ATOM)
        if lo and hi:
            return "∫(%s,%s,%s,%s)" % (inner, var, lo, hi), ATOM
        if lo or hi:
            self.warn("integral has only one limit; emitted as indefinite")
        return "∫(%s,%s)" % (inner, var), ATOM

    def _split_differential(self, items):
        """Strip a trailing d<var> and return (remaining_items, var)."""
        idx = len(items) - 1
        while idx >= 0 and isinstance(items[idx], L.Space):
            idx -= 1
        if idx < 0:
            return items, None
        # case 1: the variable sits in its own node, 'd' just before it
        var = flatten_text(items[idx])
        if len(var) == 1 and var.isalpha():
            j = idx - 1
            while j >= 0 and isinstance(items[j], L.Space):
                j -= 1
            if j >= 0 and flatten_text(items[j]) == "d":
                return items[:j], var
        # case 2: one node already reads 'dx'
        if len(var) == 2 and var[0] == "d" and var[1].isalpha():
            return items[:idx], var[1]
        return items, None

    def _sum(self, n: L.Nary) -> Tuple[str, int]:
        glyph = "∑" if n.op == "sum" else "∏"
        inner, _ = self.r(n.body)
        if not inner:
            inner = "1"
        lo, _ = self.r(n.lo) if n.lo is not None else ("", ATOM)
        hi, _ = self.r(n.hi) if n.hi is not None else ("", ATOM)
        var, start = "n", ""
        if lo:
            sp = _split_top(lo, "=")
            if sp:
                var, start = sp[0], sp[1]
            else:
                var = lo
                self.warn("%s index %r has no start value" % (n.op, lo))
        else:
            self.warn("%s has no lower limit; assumed index n" % n.op)
        if start and hi:
            return "%s(%s,%s,%s,%s)" % (glyph, inner, var, start, hi), ATOM
        self.warn("%s is missing a limit; TI-Nspire needs %s(expr,var,"
                  "start,end)" % (n.op, glyph))
        return "%s(%s,%s,%s,%s)" % (glyph, inner, var,
                                    start or "1", hi or "∞"), ATOM

    def _lim(self, n: L.Nary) -> Tuple[str, int]:
        inner, _ = self.r(n.body)
        lo, _ = self.r(n.lo) if n.lo is not None else ("", ATOM)
        var, point = "x", "0"
        if lo:
            sp = _split_top(lo, "→")
            if sp:
                var, point = sp[0], sp[1]
            else:
                self.warn("limit %r is not of the form x->a" % lo)
                var = lo
        else:
            self.warn("limit has no 'x -> a' part; assumed x -> 0")
        return "lim(%s,%s,%s)" % (inner, var, point), ATOM


def latex_to_nspire(src: str, euler: bool = False,
                    imaginary: bool = False) -> Tuple[str, List[str]]:
    """Convert one LaTeX math string to TI-Nspire syntax.

    Returns ``(text, warnings)``.
    """
    warns: List[str] = []
    tree = L.parse_latex(src, warns.append)
    r = Renderer(euler=euler, imaginary=imaginary)
    out = r.render(tree)
    return out, warns + r.warnings
