"""Pull prose and mathematics out of .docx, .tex, .md and .txt sources."""

from __future__ import annotations

import os
import re
import zipfile
from dataclasses import dataclass, field
from typing import List, Tuple

from .omml import M, W, omml_to_latex

Segment = Tuple[str, str]       # ("text"|"math", payload)


@dataclass
class Block:
    kind: str = "para"          # para | heading | blank
    level: int = 0
    segments: List[Segment] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not any(v.strip() for _, v in self.segments)


# --- .docx -----------------------------------------------------------------

def extract_docx(path: str) -> List[Block]:
    from lxml import etree

    with zipfile.ZipFile(path) as z:
        names = [n for n in ("word/document.xml",) if n in z.namelist()]
        if not names:
            raise ValueError("%s is not a Word .docx (no word/document.xml)"
                             % os.path.basename(path))
        root = etree.fromstring(z.read("word/document.xml"))

    blocks: List[Block] = []
    body = root.find(W + "body")
    if body is None:
        return blocks

    for p in body.iter(W + "p"):
        blk = Block()
        style = ""
        ppr = p.find(W + "pPr")
        if ppr is not None:
            st = ppr.find(W + "pStyle")
            if st is not None:
                style = st.get(W + "val") or ""
        if style.lower().startswith("heading"):
            blk.kind = "heading"
            digits = "".join(c for c in style if c.isdigit())
            blk.level = int(digits) if digits else 1
        elif style.lower() in ("title",):
            blk.kind = "heading"
            blk.level = 0

        for node in p.iter():
            tag = node.tag
            if not isinstance(tag, str):
                continue
            if tag in (M + "oMath",):
                latex = omml_to_latex(node)
                if latex:
                    blk.segments.append(("math", latex))
            elif tag == W + "t":
                # skip runs that live inside an equation
                if any(a.tag == M + "oMath" for a in node.iterancestors()):
                    continue
                if node.text:
                    blk.segments.append(("text", node.text))
            elif tag == W + "tab":
                blk.segments.append(("text", " "))
            elif tag == W + "br":
                blk.segments.append(("text", "\n"))

        blocks.append(blk if not blk.is_empty() else Block(kind="blank"))
    return _collapse(blocks)


# --- LaTeX / Markdown / plain text ----------------------------------------

_MATH_PATTERNS = [
    (re.compile(r"\$\$(.+?)\$\$", re.S), 1),
    (re.compile(r"\\\[(.+?)\\\]", re.S), 1),
    (re.compile(r"\\\((.+?)\\\)", re.S), 1),
    (re.compile(r"\$(.+?)\$", re.S), 1),
    (re.compile(r"\\begin\{(equation\*?|align\*?|gather\*?|displaymath)\}"
                r"(.+?)\\end\{\1\}", re.S), 2),
]

_MATHY = re.compile(r"[\\^_]|\\frac|\\int|\\sum|[0-9]\s*[-+*/=]\s*[0-9a-zA-Z]"
                    r"|[a-zA-Z]\s*[-+*/=^]\s*[0-9a-zA-Z]"
                    r"|[\u222b\u2211\u220f\u221a\u2264\u2265\u2260\u221e]")


def split_inline_math(line: str) -> List[Segment]:
    """Split a line into text/math segments on $...$, \\(...\\) etc."""
    segs: List[Segment] = []
    pos = 0
    while pos < len(line):
        best = None
        for pat, grp in _MATH_PATTERNS:
            m = pat.search(line, pos)
            if m and (best is None or m.start() < best[0].start()):
                best = (m, grp)
        if best is None:
            segs.append(("text", line[pos:]))
            break
        m, grp = best
        if m.start() > pos:
            segs.append(("text", line[pos:m.start()]))
        segs.append(("math", m.group(grp).strip()))
        pos = m.end()
    return [(k, v) for k, v in segs if v.strip() or k == "text"]


def extract_text(path_or_text: str, is_text: bool = False,
                 all_math: bool = False) -> List[Block]:
    if is_text:
        src = path_or_text
    else:
        with open(path_or_text, encoding="utf-8", errors="replace") as fh:
            src = fh.read()

    src = re.sub(r"(?m)^\s*%.*$", "", src)          # LaTeX comments
    blocks: List[Block] = []
    for raw in src.splitlines():
        line = raw.rstrip()
        if not line.strip():
            blocks.append(Block(kind="blank"))
            continue

        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            blocks.append(Block(kind="heading", level=len(m.group(1)),
                                segments=[("text", m.group(2))]))
            continue
        m = re.match(r"^\\(section|subsection|subsubsection|chapter)\*?"
                     r"\{(.*)\}\s*$", line)
        if m:
            lvl = {"chapter": 1, "section": 1, "subsection": 2,
                   "subsubsection": 3}[m.group(1)]
            blocks.append(Block(kind="heading", level=lvl,
                                segments=[("text", m.group(2))]))
            continue
        if re.match(r"^\s*\\(begin|end|documentclass|usepackage|maketitle|"
                    r"title|author|date|label|newpage|item\b)", line):
            if not re.match(r"^\s*\\begin\{(equation|align|gather|displaymath|"
                            r"bmatrix|pmatrix|matrix|cases)", line):
                continue

        segs = split_inline_math(line)
        has_math = any(k == "math" for k in (s[0] for s in segs))
        if not has_math and (all_math or _MATHY.search(line)):
            segs = [("math", line.strip())]
        blocks.append(Block(kind="para", segments=segs))
    return _collapse(blocks)


def _collapse(blocks: List[Block]) -> List[Block]:
    out: List[Block] = []
    for b in blocks:
        if b.kind == "blank":
            if out and out[-1].kind != "blank":
                out.append(b)
            continue
        out.append(b)
    while out and out[-1].kind == "blank":
        out.pop()
    return out


def extract(path: str, all_math: bool = False) -> List[Block]:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        from .pdf import extract_pdf
        return extract_pdf(path, all_math=all_math)
    if ext == ".docx":
        return extract_docx(path)
    if ext in (".doc",):
        raise ValueError(
            "legacy .doc is not supported -- open it in Word and "
            "'Save As' .docx first")
    return extract_text(path, all_math=all_math)
