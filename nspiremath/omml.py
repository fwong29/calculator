"""Convert Word's Office Math Markup (OMML) into LaTeX.

Word stores equations as ``<m:oMath>`` trees.  Converting them to LaTeX lets
the rest of the pipeline reuse one code path for .docx, .tex and plain text.
"""

from __future__ import annotations

from typing import List, Optional

M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

NARY_LATEX = {
    "∫": "\\int", "∬": "\\iint", "∭": "\\iiint",
    "∮": "\\oint", "∑": "\\sum", "∏": "\\prod",
    "⋃": "\\bigcup", "⋂": "\\bigcap",
}

ACCENT_LATEX = {
    "̂": "\\hat", "̃": "\\tilde", "̄": "\\bar",
    "̇": "\\dot", "̈": "\\ddot", "⃗": "\\vec",
    "¯": "\\bar", "^": "\\hat", "~": "\\tilde",
}

# Glyphs Word often stores literally inside a math run.
CHAR_LATEX = {
    "×": "\\times", "·": "\\cdot", "÷": "\\div",
    "≤": "\\le", "≥": "\\ge", "≠": "\\ne",
    "≈": "\\approx", "∞": "\\infty", "±": "\\pm",
    "∓": "\\mp", "→": "\\to", "⇒": "\\Rightarrow",
    "…": "\\ldots", "⋯": "\\cdots", "∂": "\\partial",
    "√": "\\sqrt", "∠": "\\angle", "°": "\\degree",
    "≡": "\\equiv", "∝": "\\propto",
}

GREEK_LATEX = {
    "α": "\\alpha", "β": "\\beta", "γ": "\\gamma",
    "δ": "\\delta", "ε": "\\epsilon", "ζ": "\\zeta",
    "η": "\\eta", "θ": "\\theta", "ι": "\\iota",
    "κ": "\\kappa", "λ": "\\lambda", "μ": "\\mu",
    "ν": "\\nu", "ξ": "\\xi", "π": "\\pi",
    "ρ": "\\rho", "σ": "\\sigma", "τ": "\\tau",
    "υ": "\\upsilon", "φ": "\\phi", "χ": "\\chi",
    "ψ": "\\psi", "ω": "\\omega",
    "Γ": "\\Gamma", "Δ": "\\Delta", "Θ": "\\Theta",
    "Λ": "\\Lambda", "Ξ": "\\Xi", "Π": "\\Pi",
    "Σ": "\\Sigma", "Φ": "\\Phi", "Ψ": "\\Psi",
    "Ω": "\\Omega",
}

FUNC_NAMES = {
    "sin", "cos", "tan", "sec", "csc", "cot", "sinh", "cosh", "tanh",
    "arcsin", "arccos", "arctan", "ln", "log", "exp", "lim", "max", "min",
    "det", "gcd", "deg",
}


def _val(el, attr: str) -> Optional[str]:
    if el is None:
        return None
    return el.get(M + attr) or el.get(attr)


def _prop(el, prop: str, child: str) -> Optional[str]:
    """Read e.g. m:fPr/m:type/@m:val -- the value lives on a child element."""
    pr = el.find(M + prop)
    if pr is None:
        return None
    c = pr.find(M + child)
    if c is None:
        return None
    return _val(c, "val")


def _brace(s: str) -> str:
    """Wrap in braces unless it is already a single token."""
    if len(s) == 1 or (s.startswith("{") and s.endswith("}")):
        return s if len(s) == 1 else s
    return "{" + s + "}"


def _esc_text(text: str) -> str:
    out: List[str] = []
    for ch in text:
        if ch in CHAR_LATEX:
            out.append(CHAR_LATEX[ch] + " ")
        elif ch in GREEK_LATEX:
            out.append(GREEK_LATEX[ch] + " ")
        elif ch in "{}#$%&_":
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


def _children(el) -> str:
    return "".join(convert(c) for c in el)


def convert(el) -> str:
    """Convert one OMML element (recursively) to LaTeX."""
    tag = el.tag
    if not isinstance(tag, str):
        return ""
    if not tag.startswith(M):
        # a plain w:r inside m:oMath (Word does this for literal text)
        if tag == W + "r" or tag == W + "t":
            return "".join(el.itertext())
        return _children(el)

    name = tag[len(M):]

    if name in ("oMath", "oMathPara", "e", "num", "den", "fName", "lim",
                "sub", "sup", "deg", "box", "borderBox", "groupChr",
                "phant", "argPr"):
        if name == "groupChr":
            return _children(el)
        return _children(el)

    if name == "r":
        txt = "".join(t.text or "" for t in el.iter(M + "t"))
        if not txt:
            txt = "".join(t.text or "" for t in el.iter(W + "t"))
        if txt in FUNC_NAMES:
            return "\\" + txt + " "
        return _esc_text(txt)

    if name == "t":
        return _esc_text(el.text or "")

    if name == "f":
        kind = _prop(el, "fPr", "type") or ""
        num = _children(el.find(M + "num")) if el.find(M + "num") is not None else ""
        den = _children(el.find(M + "den")) if el.find(M + "den") is not None else ""
        if kind == "lin":
            return "(%s)/(%s)" % (num, den)
        if kind == "noBar":
            return "\\binom{%s}{%s}" % (num, den)
        return "\\frac{%s}{%s}" % (num, den)

    if name == "rad":
        deg_el = el.find(M + "deg")
        hide = _prop(el, "radPr", "degHide")
        body = _children(el.find(M + "e")) if el.find(M + "e") is not None else ""
        deg = _children(deg_el) if deg_el is not None else ""
        if hide in ("1", "on", "true") or not deg.strip():
            return "\\sqrt{%s}" % body
        return "\\sqrt[%s]{%s}" % (deg, body)

    if name == "sSup":
        base = _children(el.find(M + "e"))
        sup = _children(el.find(M + "sup"))
        return "{%s}^{%s}" % (base, sup)

    if name == "sSub":
        base = _children(el.find(M + "e"))
        sub = _children(el.find(M + "sub"))
        return "{%s}_{%s}" % (base, sub)

    if name == "sSubSup":
        base = _children(el.find(M + "e"))
        sub = _children(el.find(M + "sub"))
        sup = _children(el.find(M + "sup"))
        return "{%s}_{%s}^{%s}" % (base, sub, sup)

    if name == "sPre":
        base = _children(el.find(M + "e"))
        sub = _children(el.find(M + "sub"))
        sup = _children(el.find(M + "sup"))
        return "{}_{%s}^{%s}%s" % (sub, sup, base)

    if name == "nary":
        chr_ = _prop(el, "naryPr", "chr") or "∫"
        op = NARY_LATEX.get(chr_, "\\int")
        sub = el.find(M + "sub")
        sup = el.find(M + "sup")
        body = _children(el.find(M + "e")) if el.find(M + "e") is not None else ""
        out = op
        if sub is not None and _children(sub).strip():
            out += "_{%s}" % _children(sub)
        if sup is not None and _children(sup).strip():
            out += "^{%s}" % _children(sup)
        return out + " " + body

    if name == "d":
        beg = _prop(el, "dPr", "begChr")
        end = _prop(el, "dPr", "endChr")
        sep = _prop(el, "dPr", "sepChr")
        parts = [_children(e) for e in el.findall(M + "e")]
        inner = (sep or ",").join(parts) if len(parts) > 1 else (
            parts[0] if parts else "")
        beg = "(" if beg is None else beg
        end = ")" if end is None else end
        if beg == "|" and end == "|":
            return "\\left|%s\\right|" % inner
        if beg == "{":
            beg = "\\{"
        if end == "}":
            end = "\\}"
        if beg == "":
            beg = "."
        if end == "":
            end = "."
        return "\\left%s%s\\right%s" % (beg, inner, end)

    if name == "func":
        fname = _children(el.find(M + "fName")) if el.find(M + "fName") is not None else ""
        body = _children(el.find(M + "e")) if el.find(M + "e") is not None else ""
        fname = fname.strip()
        bare = fname.lstrip("\\").strip()
        if bare in FUNC_NAMES:
            return "\\%s{%s}" % (bare, body) if bare == "lim" else \
                   "\\%s(%s)" % (bare, body)
        return "%s(%s)" % (fname, body)

    if name == "limLow":
        base = _children(el.find(M + "e")).strip()
        lim = _children(el.find(M + "lim"))
        bare = base.lstrip("\\").strip()
        if bare == "lim":
            return "\\lim_{%s} " % lim
        return "%s_{%s}" % (base, lim)

    if name == "limUpp":
        base = _children(el.find(M + "e")).strip()
        lim = _children(el.find(M + "lim"))
        return "%s^{%s}" % (base, lim)

    if name == "acc":
        chr_ = _prop(el, "accPr", "chr") or "̂"
        body = _children(el.find(M + "e")) if el.find(M + "e") is not None else ""
        return "%s{%s}" % (ACCENT_LATEX.get(chr_, "\\hat"), body)

    if name == "bar":
        body = _children(el.find(M + "e")) if el.find(M + "e") is not None else ""
        pos = _prop(el, "barPr", "pos")
        return "\\underline{%s}" % body if pos == "bot" else "\\overline{%s}" % body

    if name == "m":
        rows = []
        for mr in el.findall(M + "mr"):
            rows.append(" & ".join(_children(e) for e in mr.findall(M + "e")))
        return "\\begin{bmatrix}" + " \\\\ ".join(rows) + "\\end{bmatrix}"

    if name == "eqArr":
        rows = [_children(e) for e in el.findall(M + "e")]
        return "\\begin{aligned}" + " \\\\ ".join(rows) + "\\end{aligned}"

    if name.endswith("Pr") or name in ("ctrlPr", "rPr"):
        return ""

    return _children(el)


def omml_to_latex(el) -> str:
    """Convert an ``m:oMath`` element to a LaTeX string."""
    return " ".join(convert(el).split())
