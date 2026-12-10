"""Fold typographic Unicode into forms the handheld can display.

A study guide exported to PDF is full of characters the TI-Nspire font does
not have: superscript ``ᵖ``, subscript ``ₙ``, vulgar fractions, curly
quotes, the minus sign U+2212.  Those come out as blanks or boxes on the
screen, so they are rewritten as ``^p``, ``_n``, ``1/2``, ``'`` and ``-``.

Glyphs the handheld *does* have -- the ones on its own symbol palettes:
∫ ∑ ∏ √ π θ ∞ ≤ ≥ ≠ ± · and the Greek letters -- are left alone.
"""

from __future__ import annotations

SUPERSCRIPT = {
    "⁰": "0", "¹": "1", "²": "2", "³": "3",
    "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7",
    "⁸": "8", "⁹": "9",
    "⁺": "+", "⁻": "-", "⁼": "=", "⁽": "(",
    "⁾": ")", "ⁿ": "n", "ⁱ": "i",
    "ᵃ": "a", "ᵇ": "b", "ᶜ": "c", "ᵈ": "d",
    "ᵉ": "e", "ᶠ": "f", "ᵍ": "g", "ʰ": "h",
    "ʲ": "j", "ᵏ": "k", "ˡ": "l", "ᵐ": "m",
    "ᵒ": "o", "ᵖ": "p", "ʳ": "r", "ˢ": "s",
    "ᵗ": "t", "ᵘ": "u", "ᵛ": "v", "ʷ": "w",
    "ˣ": "x", "ʸ": "y", "ᶻ": "z",
}

SUBSCRIPT = {
    "₀": "0", "₁": "1", "₂": "2", "₃": "3",
    "₄": "4", "₅": "5", "₆": "6", "₇": "7",
    "₈": "8", "₉": "9",
    "₊": "+", "₋": "-", "₌": "=", "₍": "(",
    "₎": ")",
    "ₐ": "a", "ₑ": "e", "ₕ": "h", "ᵢ": "i",
    "ⱼ": "j", "ₖ": "k", "ₗ": "l", "ₘ": "m",
    "ₙ": "n", "ₒ": "o", "ₚ": "p", "ᵣ": "r",
    "ₛ": "s", "ₜ": "t", "ᵤ": "u", "ᵥ": "v",
    "ₓ": "x",
}

FRACTIONS = {
    "½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4",
    "¾": "3/4", "⅕": "1/5", "⅖": "2/5", "⅗": "3/5",
    "⅘": "4/5", "⅙": "1/6", "⅚": "5/6", "⅛": "1/8",
    "⅜": "3/8", "⅝": "5/8", "⅞": "7/8", "⅐": "1/7",
    "⅑": "1/9", "⅒": "1/10",
}

SIMPLE = {
    "−": "-",      # minus sign
    "–": "-", "—": "-", "‐": "-", "‑": "-",
    "‘": "'", "’": "'", "′": "'", "″": "''",
    "“": '"', "”": '"', "„": '"',
    " ": " ", " ": " ", " ": " ", " ": " ",
    "​": "", "‌": "", "‍": "", "﻿": "",
    "•": "-", "··": "..", "…": "...",
    "⁄": "/", "˜": "~",
}


def _runs(text: str, table: dict, marker: str) -> str:
    """Rewrite each run of mapped characters as marker or marker(...)."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] in table:
            j = i
            buf = []
            while j < n and text[j] in table:
                buf.append(table[text[j]])
                j += 1
            body = "".join(buf)
            if len(body) == 1:
                out.append(marker + body)
            else:
                out.append(marker + "(" + body + ")")
            i = j
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def normalise(text: str) -> str:
    """Make text safe to show on a TI-Nspire screen."""
    if not text:
        return text
    for src, dst in FRACTIONS.items():
        text = text.replace(src, dst)
    text = _runs(text, SUPERSCRIPT, "^")
    text = _runs(text, SUBSCRIPT, "_")
    for src, dst in SIMPLE.items():
        text = text.replace(src, dst)
    return text
