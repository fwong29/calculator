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


def _line_text(chars) -> str:
    chars = sorted(chars, key=lambda c: c["x0"])
    return " ".join("".join(c["text"] for c in chars).split())


def _group_lines(chars, exclude):
    """Cluster characters into lines, skipping anything inside a table."""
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

    lines = []
    for top in sorted(buckets):
        cs = buckets[top]
        text = _line_text(cs)
        if not text:
            continue
        solid = [c for c in cs if c["text"].strip()] or cs
        lines.append({
            "top": float(top),
            "x0": min(c["x0"] for c in solid),
            "size": max(round(c["size"], 1) for c in solid),
            "text": text,
        })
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
                        and abs(ln["x0"] - prev["x0"]) < 2.0
                        and ln["top"] - prev["top"] <= ln["size"] * 1.6)

                if cont:
                    blocks[-1].segments = _segments(
                        prev["text"] + " " + ln["text"], all_math)
                    prev["text"] = prev["text"] + " " + ln["text"]
                    prev["top"] = ln["top"]
                    continue

                text = ln["text"]
                if bullet:
                    text = "- " + text
                blocks.append(Block(
                    kind="heading" if heading else "para",
                    level=1 if heading else 0,
                    segments=_segments(text, all_math)))
                prev = {"heading": heading, "x0": ln["x0"],
                        "top": ln["top"], "text": text}

            blocks.append(Block(kind="blank"))

    if not any_text:
        raise PdfNotTextual(
            "this PDF has no text layer -- it looks like a scan or images. "
            "Run OCR on it first, or paste the text in by hand.")

    while blocks and blocks[-1].kind == "blank":
        blocks.pop()
    return blocks
