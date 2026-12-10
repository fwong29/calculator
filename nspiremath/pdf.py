"""Read a PDF's text layer, keeping headings, bullets and tables.

A study guide is mostly prose with inline mathematics already written in
readable notation, so the text is taken as it stands rather than being run
through the LaTeX converter.  What matters is structure: which lines are
headings, which lines are a wrapped continuation of the line above, and
where the tables are.

Headings are found by font size, continuations by the vertical gap (a
wrapped line sits closer to its predecessor than a new item does), and
tables by pdfplumber, whose cell extraction also reassembles characters
that a PDF put in a fallback font at a slightly different baseline.
"""

from __future__ import annotations

from typing import List, Optional

from .extract import Block, split_inline_math
from .textnorm import normalise


class PdfNotTextual(Exception):
    """The PDF has no usable text layer (it is probably a scan)."""


# A script (superscript or subscript) is set in a smaller font than the line
# it belongs to, and its baseline is shifted off that line's baseline by a
# fraction of the base font size.  These bounds are wide enough for the usual
# typesetting and still narrow enough to leave genuinely small body text --
# a note set two points down from the body -- as a line of its own.
_SCRIPT_SIZE = 0.92     # a script is at most this fraction of the base size
_SUP_RISE = (0.15, 0.75)
_SUB_DROP = (0.10, 0.60)


def _line_text(chars) -> str:
    chars = sorted(chars, key=lambda c: c["x0"])
    return " ".join("".join(c["text"] for c in chars).split())


def _render(parts) -> str:
    """Flatten (role, char) pairs, writing scripts as ^x and _x.

    A run of several script characters is bracketed, so that a squared
    binomial reads x^(n+1) rather than the ambiguous x^n+1.
    """
    out = []
    i, n = 0, len(parts)
    while i < n:
        role, c = parts[i]
        if role == "base":
            out.append(c["text"])
            i += 1
            continue
        j = i
        buf = []
        while j < n and parts[j][0] == role:
            buf.append(parts[j][1]["text"])
            j += 1
        i = j
        text = "".join(buf).strip()
        if not text:
            continue
        mark = "^" if role == "sup" else "_"
        out.append(mark + text if len(text) == 1 else mark + "(" + text + ")")
    return " ".join("".join(out).split())


def _runs(chars, exclude):
    """Cluster characters into runs sharing a baseline, skipping tables."""
    def inside(c):
        for x0, top, x1, bottom in exclude:
            if (c["x0"] >= x0 - 1 and c["x1"] <= x1 + 1
                    and c["top"] >= top - 1 and c["bottom"] <= bottom + 1):
                return True
        return False

    buckets = {}
    for c in chars:
        # keep spaces: they are real characters and dropping them would run
        # every word of the line together
        if inside(c):
            continue
        buckets.setdefault(round(c["top"]), []).append(c)

    runs = []
    for top in sorted(buckets):
        cs = buckets[top]
        solid = [c for c in cs if c["text"].strip()]
        if not solid:
            continue
        runs.append({
            "top": float(top),
            "chars": cs,
            "solid": solid,
            "x0": min(c["x0"] for c in solid),
            "x1": max(c["x1"] for c in solid),
            "baseline": max(c["bottom"] for c in solid),
            "size": max(round(c["size"], 1) for c in solid),
            "scripts": [],
        })
    return runs


def _run_body_size(runs) -> float:
    counts = {}
    for r in runs:
        counts[r["size"]] = counts.get(r["size"], 0) + len(r["solid"])
    if not counts:
        return 12.0
    return max(counts.items(), key=lambda kv: kv[1])[0]


def _role(small, base):
    """Say whether `small` sits as a script on `base`, and which kind."""
    if small is base:
        return None
    if small["size"] > base["size"] * _SCRIPT_SIZE:
        return None
    if small["x1"] < base["x0"] - 1 or small["x0"] > base["x1"] + 1:
        return None
    shift = base["baseline"] - small["baseline"]
    size = base["size"]
    lo, hi = _SUP_RISE
    if lo * size <= shift <= hi * size:
        return "sup"
    lo, hi = _SUB_DROP
    if lo * size <= -shift <= hi * size:
        return "sub"
    return None


def _attach_scripts(runs):
    """Fold script runs into the run they belong to; return what is left.

    A PDF sets a superscript as its own run, a few points above the line it
    belongs to.  Left alone it becomes a line of stray digits -- a squared
    term turning into a bare "22" -- so each small run is matched to the
    nearest base run whose baseline is the right distance away.
    """
    body = _run_body_size(runs)
    bases = [r for r in runs if r["size"] >= body * 0.9]
    folded = set()
    for idx, r in enumerate(runs):
        if r["size"] >= body * 0.9:
            continue
        best = None
        for b in bases:
            role = _role(r, b)
            if role is None:
                continue
            gap = abs(b["baseline"] - r["baseline"])
            if best is None or gap < best[0]:
                best = (gap, b, role)
        if best is not None:
            best[1]["scripts"].append((best[2], r))
            folded.add(idx)
    return [r for i, r in enumerate(runs) if i not in folded]


def _group_lines(chars, exclude):
    """Cluster characters into lines, with scripts folded into their base."""
    kept = _attach_scripts(_runs(chars, exclude))

    lines = []
    for r in kept:
        parts = [("base", c) for c in r["chars"]]
        for role, s in r["scripts"]:
            parts.extend((role, c) for c in s["chars"])
        parts.sort(key=lambda p: p[1]["x0"])
        text = _render(parts)
        if not text:
            continue
        lines.append({
            "top": r["top"],
            "x0": r["x0"],
            "x1": r["x1"],
            "size": r["size"],
            "text": text,
        })
    lines.sort(key=lambda ln: ln["top"])
    return lines


def _without_header(rows):
    """Drop a column-header row, which carries nothing once rows are flattened."""
    if len(rows) < 3:
        return rows
    head = [(c or "").strip() for c in rows[0]]
    if not head or max((len(c) for c in head), default=0) > 24:
        return rows
    rest = max((len(c or "") for r in rows[1:] for c in r), default=0)
    return rows[1:] if rest > 40 else rows


def _body_size(lines) -> float:
    counts = {}
    for ln in lines:
        counts[ln["size"]] = counts.get(ln["size"], 0) + len(ln["text"])
    if not counts:
        return 12.0
    return max(counts.items(), key=lambda kv: kv[1])[0]


# A line opening with one of these starts a new item rather than continuing
# the line above it.
_BULLETS = "\u2022\u25e6\u25aa\u2023\u00b7\u2043*\u2013\u2014"


def _segments(text: str, all_math: bool):
    text = normalise(text)
    segs = split_inline_math(text)
    if all_math and not any(k == "math" for k, _ in segs):
        return [("math", text.strip())]
    return segs


def extract_pdf(path: str, all_math: bool = False) -> List[Block]:
    try:
        import pdfplumber
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "reading PDFs needs pdfplumber -- pip install pdfplumber") from exc

    blocks: List[Block] = []
    any_text = False

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            tables = page.find_tables()
            boxes = [t.bbox for t in tables]
            lines = _group_lines(page.chars, boxes)
            if lines:
                any_text = True

            body = _body_size(lines) if lines else 12.0
            margin = min((ln["x0"] for ln in lines), default=0.0)
            # A wrapped line runs to the right-hand edge of the text; a line
            # that stops short of it has finished what it had to say, so the
            # line below starts something new.  Without this, consecutive
            # bullets and stacked formulae are glued into one long line.
            right = max((ln["x1"] for ln in lines
                         if ln["size"] <= body * 1.1), default=0.0)

            items = [("line", ln["top"], ln) for ln in lines]
            for t in tables:
                items.append(("table", t.bbox[1], t))
            items.sort(key=lambda it: it[1])

            prev = None
            for kind, _y, obj in items:
                if kind == "table":
                    blocks.append(Block(kind="blank"))
                    for row in _without_header(obj.extract()):
                        cells = [normalise(" ".join((c or "").split()))
                                 for c in row]
                        cells = [c for c in cells if c]
                        if not cells:
                            continue
                        text = (cells[0] if len(cells) == 1
                                else cells[0] + ": " + " ".join(cells[1:]))
                        blocks.append(Block(
                            kind="para",
                            segments=_segments("- " + text, all_math)))
                    blocks.append(Block(kind="blank"))
                    prev = None
                    continue

                ln = obj
                # drop running heads and page numbers
                if ln["size"] < body * 0.75:
                    continue

                heading = ln["size"] >= body * 1.2
                bullet = (not heading) and ln["x0"] > margin + 8

                cont = (prev is not None
                        and prev["heading"] == heading
                        and ln["text"][:1] not in _BULLETS
                        and abs(ln["x0"] - prev["x0"]) < 2.0
                        and ln["top"] - prev["top"] <= ln["size"] * 1.6
                        and prev["x1"] >= right - ln["size"] * 1.8)

                if cont:
                    blocks[-1].segments = _segments(
                        prev["text"] + " " + ln["text"], all_math)
                    prev["text"] = prev["text"] + " " + ln["text"]
                    prev["top"] = ln["top"]
                    prev["x1"] = ln["x1"]
                    continue

                text = ln["text"]
                if bullet:
                    text = "- " + text
                blocks.append(Block(
                    kind="heading" if heading else "para",
                    level=1 if heading else 0,
                    segments=_segments(text, all_math)))
                prev = {"heading": heading, "x0": ln["x0"],
                        "x1": ln["x1"], "top": ln["top"], "text": text}

            blocks.append(Block(kind="blank"))

    if not any_text:
        raise PdfNotTextual(
            "this PDF has no text layer -- it looks like a scan or images. "
            "Run OCR on it first, or paste the text in by hand.")

    while blocks and blocks[-1].kind == "blank":
        blocks.pop()
    return blocks
