"""Symbol and function tables mapping LaTeX to TI-Nspire input syntax.

TI-Nspire accepts a set of Unicode operator glyphs (the ones its own catalog
inserts): the n-ary operators, the radical sign, infinity, Greek letters and
the relational signs. Those are used here in preference to ASCII fallbacks
because they are what the handheld itself produces, so they round-trip.
"""

# --- Greek -----------------------------------------------------------------
GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ",
    "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ",
    "eta": "η", "theta": "θ", "vartheta": "ϑ", "iota": "ι",
    "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν",
    "xi": "ξ", "pi": "π", "varpi": "π", "rho": "ρ",
    "varrho": "ρ", "sigma": "σ", "varsigma": "ς",
    "tau": "τ", "upsilon": "υ", "phi": "φ",
    "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ",
    "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π", "Sigma": "Σ",
    "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}

# --- plain symbol substitutions -------------------------------------------
# value, kind  (kind drives precedence: rel < add < mul < atom)
SYMBOLS = {
    "cdot": ("*", "mul"), "times": ("*", "mul"), "ast": ("*", "mul"),
    "div": ("/", "mul"),
    "pm": ("±", "add"), "mp": ("∓", "add"),
    "le": ("≤", "rel"), "leq": ("≤", "rel"),
    "ge": ("≥", "rel"), "geq": ("≥", "rel"),
    "ne": ("≠", "rel"), "neq": ("≠", "rel"),
    "lt": ("<", "rel"), "gt": (">", "rel"),
    "approx": ("≈", "rel"), "sim": ("≈", "rel"),
    "infty": ("∞", "atom"),
    "to": ("→", "rel"), "rightarrow": ("→", "rel"),
    "longrightarrow": ("→", "rel"), "mapsto": ("→", "rel"),
    "Rightarrow": ("⇒", "rel"), "implies": ("⇒", "rel"),
    "ldots": ("...", "atom"), "dots": ("...", "atom"),
    "cdots": ("...", "atom"), "dotsc": ("...", "atom"),
    "degree": ("°", "atom"), "circ": ("°", "atom"),
    "prime": ("'", "atom"),
    "lbrace": ("{", "atom"), "rbrace": ("}", "atom"),
    "{": ("{", "atom"), "}": ("}", "atom"),
    "%": ("%", "atom"), "$": ("$", "atom"), "&": ("&", "atom"),
    "#": ("#", "atom"), "_": ("_", "atom"),
    "backslash": ("\\", "atom"),
    "angle": ("∠", "atom"),
    "theta_deg": ("°", "atom"),
}

# Symbols with no TI-Nspire equivalent -> emitted verbatim, with a warning.
UNSUPPORTED = {
    "cup": "∪", "cap": "∩", "subset": "⊂",
    "subseteq": "⊆", "in": "∈", "notin": "∉",
    "forall": "∀", "exists": "∃", "nabla": "∇",
    "partial": "∂", "emptyset": "∅", "oplus": "⊕",
    "otimes": "⊗", "perp": "⊥", "parallel": "∥",
    "equiv": "≡", "propto": "∝", "therefore": "∴",
}

# --- functions -------------------------------------------------------------
# LaTeX name -> TI-Nspire function name
FUNCS = {
    "sin": "sin", "cos": "cos", "tan": "tan",
    "sec": "sec", "csc": "csc", "cot": "cot",
    "arcsin": "arcsin", "arccos": "arccos", "arctan": "arctan",
    "sinh": "sinh", "cosh": "cosh", "tanh": "tanh",
    "sech": "sech", "csch": "csch", "coth": "coth",
    "arcsinh": "arcsinh", "arccosh": "arccosh", "arctanh": "arctanh",
    "ln": "ln", "log": "log", "exp": "e^",
    "det": "det", "dim": "dim", "gcd": "gcd", "lcm": "lcm",
    "min": "min", "max": "max", "abs": "abs",
    "deg": "deg", "mod": "mod", "sign": "sign", "sgn": "sign",
}

# Trig inverses written as sin^{-1} are valid Nspire too; both forms work.
NARY = {
    "∫": "int", "∑": "sum", "∏": "prod",
    "∮": "oint", "∬": "iint", "∭": "iiint",
    "⋃": "bigcup", "⋂": "bigcap",
}

NARY_OUT = {
    "int": "∫", "sum": "∑", "prod": "∏",
    "oint": "∮", "iint": "∫", "iiint": "∫",
}

# TI-Nspire's dedicated constants (what ctrl-e / the catalog insert).
EULER = "ℯ"       # U+212F SCRIPT SMALL E
IMAGINARY = "ⅈ"   # U+2148 DOUBLE-STRUCK ITALIC SMALL I
SQRT = "√"
