"""Tokenise and parse LaTeX math into a small AST."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .symbols import GREEK, SYMBOLS, UNSUPPORTED, FUNCS

# --- AST -------------------------------------------------------------------

@dataclass
class Node:
    pass


@dataclass
class Lit(Node):
    text: str
    kind: str = "atom"          # atom | rel | add | mul


@dataclass
class Row(Node):
    items: List[Node] = field(default_factory=list)


@dataclass
class Sup(Node):
    base: Node
    exp: Node


@dataclass
class Sub(Node):
    base: Node
    idx: Node


@dataclass
class Frac(Node):
    num: Node
    den: Node


@dataclass
class Root(Node):
    rad: Node
    deg: Optional[Node] = None


@dataclass
class Nary(Node):
    op: str                     # int | sum | prod | oint | lim
    body: Optional[Node] = None
    lo: Optional[Node] = None
    hi: Optional[Node] = None


@dataclass
class Call(Node):
    name: str
    args: List[Node] = field(default_factory=list)
    raw: bool = False           # render name without parentheses


@dataclass
class Delim(Node):
    open: str
    body: Node
    close: str


@dataclass
class Matrix(Node):
    rows: List[List[Node]] = field(default_factory=list)


@dataclass
class Space(Node):
    pass


@dataclass
class Unknown(Node):
    src: str


# --- lexer -----------------------------------------------------------------

SPACE_CMDS = {",", ";", ":", "!", " ", "quad", "qquad", "thinspace",
              "medspace", "thickspace", "hspace", "vspace", "nobreak"}
STYLE_CMDS = {"mathrm", "mathit", "mathbf", "mathsf", "mathtt", "mathcal",
              "mathbb", "mathfrak", "text", "textrm", "textbf", "textit",
              "operatorname", "mbox", "displaystyle", "textstyle",
              "scriptstyle", "limits", "nolimits", "left", "right", "big",
              "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr"}

# An n-ary operator's body stops here: a sum or integral binds tighter than
# a relation, so "\sum a_n = b" is (sum of a_n) = b, not a sum of "a_n = b".
REL_CMDS = {"le", "leq", "ge", "geq", "ne", "neq", "approx", "sim", "equiv",
            "to", "rightarrow", "longrightarrow", "Rightarrow", "implies",
            "mapsto", "propto", "lt", "gt", "in", "notin", "subset",
            "subseteq", "therefore"}
REL_CHARS = set("=<>")

OPEN_DELIMS = {"(": ")", "[": "]", "\\{": "\\}", "|": "|", "\\|": "\\|",
               "\\langle": "\\rangle", ".": "."}


def tokenize(src: str):
    toks = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "\\":
            if i + 1 < n and not src[i + 1].isalpha():
                toks.append(("cmd", src[i + 1]))
                i += 2
                continue
            j = i + 1
            while j < n and src[j].isalpha():
                j += 1
            toks.append(("cmd", src[i + 1:j]))
            i = j
            continue
        if c in "{}^_&":
            toks.append((c, None))
            i += 1
            continue
        if c == "$":
            i += 1
            continue
        if c.isspace():
            i += 1
            continue
        if c.isdigit():
            j = i
            while j < n and (src[j].isdigit() or
                             (src[j] == "." and j + 1 < n and src[j + 1].isdigit())):
                j += 1
            toks.append(("num", src[i:j]))
            i = j
            continue
        toks.append(("c", c))
        i += 1
    return toks


# --- parser ----------------------------------------------------------------

class Parser:
    def __init__(self, toks, warn):
        self.t = toks
        self.i = 0
        self.warn = warn

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def next(self):
        tok = self.peek()
        self.i += 1
        return tok

    def eof(self):
        return self.i >= len(self.t)

    # --- entry
    def parse(self) -> Row:
        return Row(self.parse_items(lambda: False))

    def parse_items(self, stop) -> List[Node]:
        out: List[Node] = []
        while not self.eof():
            if stop():
                break
            kind, val = self.peek()
            if kind == "}":
                break
            if kind == "cmd" and val in ("end", "right"):
                break
            if kind == "&" or (kind == "cmd" and val == "\\"):
                break
            node = self.parse_one()
            if node is None:
                continue
            # postfix ^ and _
            node = self.attach_scripts(node)
            out.append(node)
        return out

    def attach_scripts(self, node):
        while True:
            kind, val = self.peek()
            if kind == "^":
                self.next()
                node = Sup(node, self.parse_group())
            elif kind == "_":
                self.next()
                node = Sub(node, self.parse_group())
            else:
                return node

    def parse_group(self) -> Node:
        kind, val = self.peek()
        if kind == "{":
            self.next()
            items = self.parse_items(lambda: False)
            if self.peek()[0] == "}":
                self.next()
            return Row(items)
        node = self.parse_one()
        return node if node is not None else Row([])

    def parse_one(self) -> Optional[Node]:
        kind, val = self.next()
        if kind is None:
            return None
        if kind == "{":
            items = self.parse_items(lambda: False)
            if self.peek()[0] == "}":
                self.next()
            return Row(items)
        if kind == "num":
            return Lit(val, "atom")
        if kind == "c":
            if val in "+-":
                return Lit(val, "add")
            if val in "*/":
                return Lit("*" if val == "*" else "/", "mul")
            if val in "=<>":
                return Lit(val, "rel")
            if val == "(":
                body = Row(self.parse_items(lambda: self.peek() == ("c", ")")))
                if self.peek() == ("c", ")"):
                    self.next()
                return Delim("(", body, ")")
            if val == "|":
                body = Row(self.parse_items(lambda: self.peek() == ("c", "|")))
                if self.peek() == ("c", "|"):
                    self.next()
                return Call("abs", [body])
            if val == "[":
                body = Row(self.parse_items(lambda: self.peek() == ("c", "]")))
                if self.peek() == ("c", "]"):
                    self.next()
                return Delim("(", body, ")")
            return Lit(val, "atom")
        if kind == "cmd":
            return self.parse_cmd(val)
        return None

    def parse_cmd(self, name: str) -> Optional[Node]:
        if name in SPACE_CMDS:
            if name in ("hspace", "vspace"):
                self.parse_group()
            return Space()
        if name in ("left", "right"):
            # delimiter handling: \left<d> ... \right<d>
            if name == "left":
                d = self.read_delim()
                body = Row(self.parse_items(
                    lambda: self.peek() == ("cmd", "right")))
                if self.peek() == ("cmd", "right"):
                    self.next()
                    self.read_delim()
                if d == "|":
                    return Call("abs", [body])
                if d == "\\{":
                    return Delim("{", body, "}")
                return Delim("(", body, ")")
            return Space()
        if name in STYLE_CMDS:
            if name in ("text", "textrm", "textbf", "textit", "mbox",
                        "mathrm", "operatorname"):
                g = self.parse_group()
                return self.styled_text(g)
            return Space()
        if name == "begin":
            env = self.read_env_name()
            return self.parse_env(env)
        if name == "frac" or name == "dfrac" or name == "tfrac" or name == "cfrac":
            return Frac(self.parse_group(), self.parse_group())
        if name == "sqrt":
            deg = None
            if self.peek() == ("c", "["):
                self.next()
                deg = Row(self.parse_items(lambda: self.peek() == ("c", "]")))
                if self.peek() == ("c", "]"):
                    self.next()
            return Root(self.parse_group(), deg)
        if name == "binom" or name == "choose":
            n1, n2 = self.parse_group(), self.parse_group()
            return Call("nCr", [n1, n2])
        if name in ("int", "iint", "iiint", "oint", "sum", "prod", "lim",
                    "intop", "smallint"):
            return self.parse_nary(name)
        if name in ("abs",):
            return Call("abs", [self.parse_group()])
        if name in GREEK:
            return Lit(GREEK[name], "atom")
        if name in SYMBOLS:
            text, kind = SYMBOLS[name]
            return Lit(text, kind)
        if name in UNSUPPORTED:
            self.warn("no TI-Nspire equivalent for \\%s; emitted as '%s'"
                      % (name, UNSUPPORTED[name]))
            return Lit(UNSUPPORTED[name], "atom")
        if name in FUNCS:
            return self.parse_func(name)
        if name in ("overline", "bar"):
            g = self.parse_group()
            self.warn("\\%s is ambiguous on TI-Nspire (conjugate vs mean); "
                      "emitted as conj()" % name)
            return Call("conj", [g])
        if name in ("vec", "hat", "tilde", "dot", "ddot", "underline"):
            g = self.parse_group()
            self.warn("\\%s accent dropped (no TI-Nspire equivalent)" % name)
            return g
        if name == "partial":
            return Lit("∂", "atom")
        if name in ("cdot", "times"):
            return Lit("*", "mul")
        if name == "\\":
            return Space()
        self.warn("unknown LaTeX command \\%s left as-is" % name)
        return Unknown("\\" + name)

    # --- helpers
    def styled_text(self, node) -> Node:
        from .nspire import flatten_text
        txt = flatten_text(node)
        if txt == "d":
            return Lit("d", "atom")
        if txt in FUNCS:
            return Lit(FUNCS[txt], "atom")
        return Lit(txt, "atom")

    def read_delim(self) -> str:
        kind, val = self.peek()
        if kind == "c" and val in "()[]|.":
            self.next()
            return val
        if kind == "cmd" and val in ("{", "}", "|", "langle", "rangle",
                                     "lbrace", "rbrace", "lvert", "rvert",
                                     "lVert", "rVert"):
            self.next()
            return "\\" + val
        return "("

    def read_env_name(self) -> str:
        if self.peek()[0] == "{":
            self.next()
            name = []
            while not self.eof() and self.peek()[0] != "}":
                k, v = self.next()
                name.append(v if v else "")
            if self.peek()[0] == "}":
                self.next()
            return "".join(name)
        return ""

    def parse_env(self, env: str) -> Node:
        matrixy = {"matrix", "pmatrix", "bmatrix", "Bmatrix", "vmatrix",
                   "Vmatrix", "smallmatrix", "array", "cases", "aligned",
                   "align", "gather", "split", "eqnarray"}
        if env.rstrip("*") not in matrixy:
            self.warn("environment %r not supported; contents inlined" % env)
        if env == "array":
            self.parse_group()      # column spec
        rows: List[List[Node]] = [[]]
        while not self.eof():
            if self.peek() == ("cmd", "end"):
                self.next()
                self.read_env_name()
                break
            items = self.parse_items(lambda: False)
            rows[-1].append(Row(items))
            kind, val = self.peek()
            if kind == "&":
                self.next()
                continue
            if kind == "cmd" and val == "\\":
                self.next()
                rows.append([])
                continue
            if kind == "}":
                self.next()
                continue
            if self.peek() == ("cmd", "end"):
                continue
            if self.eof():
                break
            self.next()
        rows = [r for r in rows if any(
            not isinstance(c, Row) or c.items for c in r)]
        if env.rstrip("*") in ("aligned", "align", "gather", "split",
                               "eqnarray", "cases"):
            return Matrix(rows)     # caller flattens these to lines
        return Matrix(rows)

    def parse_func(self, name: str) -> Node:
        fn = FUNCS[name]
        base_arg = None
        power = None
        # \log_2, \sin^2
        while True:
            kind, val = self.peek()
            if kind == "_":
                self.next()
                base_arg = self.parse_group()
            elif kind == "^":
                self.next()
                power = self.parse_group()
            else:
                break
        arg = self.parse_func_arg()
        if name == "exp":
            node: Node = Call("ℯ^", [arg], raw=True)
        elif name == "log" and base_arg is not None:
            node = Call("log", [arg, base_arg])
        elif base_arg is not None:
            node = Call(fn, [arg, base_arg])
        else:
            node = Call(fn, [arg])
        if power is not None:
            node = Sup(node, power)
        return node

    def parse_func_arg(self) -> Node:
        kind, val = self.peek()
        if kind is None:
            return Row([])
        if kind == "{" or (kind == "c" and val == "(") or kind == "cmd":
            if kind == "cmd" and val in ("left",):
                return self.parse_one()
            if kind == "cmd" and val in SPACE_CMDS:
                self.next()
                return self.parse_func_arg()
            if kind == "cmd" and (val in FUNCS or val == "frac"):
                return self.parse_one()
            if kind == "cmd":
                return self.parse_one()
            return self.parse_group()
        # a bare atom, plus any ^ _ attached to it
        node = self.parse_one()
        return self.attach_scripts(node) if node else Row([])

    def parse_nary(self, name: str) -> Node:
        op = {"intop": "int", "smallint": "int"}.get(name, name)
        lo = hi = None
        while True:
            kind, val = self.peek()
            if kind == "_":
                self.next()
                lo = self.parse_group()
            elif kind == "^":
                self.next()
                hi = self.parse_group()
            elif kind == "cmd" and val in ("limits", "nolimits",
                                           "displaystyle"):
                self.next()
            else:
                break
        def stop():
            k, v = self.peek()
            if k == "&" or (k == "cmd" and v == "\\"):
                return True
            if k == "c" and v in REL_CHARS:
                return True
            if k == "cmd" and v in REL_CMDS:
                return True
            return False

        body = Row(self.parse_items(stop))
        return Nary(op, body, lo, hi)


def parse_latex(src: str, warn=None) -> Row:
    warns: List[str] = []
    w = warn if warn is not None else warns.append
    p = Parser(tokenize(src), w)
    return p.parse()
