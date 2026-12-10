# nspire-math

Get mathematics — a Word document, a LaTeX file, or just a block of typed
text — from a MacBook Air onto a TI-Nspire CX II, with integrals, sums,
powers, roots and Greek letters intact.

```
notes.docx ──► equations pulled out of Word (OMML)
   .pdf          │   text layer read, headings/bullets/tables kept
   .tex          │
   .md           ├─► rewritten in TI-Nspire syntax:  ∫(x^2,x,0,1)
   .txt          │
                 ├─► notes.tns   a document you copy straight to the handheld
                 ├─► notes.nspire.txt  paste-ready text, for real Math Boxes
                 └─► notes.report.md   what converted, what to check
```

`∫_0^1 x² dx` becomes `∫(x^2,x,0,1)`, which is exactly what the calculator
expects. The `.tns` file is written directly by this project — no Rust
toolchain, no Luna, no TI software needed to produce it.

## Install

You need Python 3.9+ (macOS ships it; `brew install python` is fine too).

```bash
git clone https://github.com/fwong29/calculator.git
cd calculator
make venv
source .venv/bin/activate
```

Or without the Makefile:

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

## Where does the text go?

Nowhere in particular — there is no upload folder. You keep your notes wherever
you like and name the file when you run the command. Three ways:

**1. A Word document or PDF you already have.** Point at it:

```bash
python3 -m nspiremath convert ~/Desktop/calc-notes.docx
python3 -m nspiremath convert ~/Desktop/study-guide.pdf
```

A PDF needs a text layer — anything exported from Word, Google Docs, LaTeX
or a browser has one. A scan or a photo of a page does not, and you will get
a clear error rather than an empty document.

**2. Text you type yourself.** Make a plain text file anywhere — TextEdit
(*Format ▸ Make Plain Text*), VS Code, anything — and point at that:

```bash
python3 -m nspiremath convert ~/Desktop/mynotes.txt
```

One expression per line, prose on its own lines. The tool works out which
lines are mathematics and which are words, so you can mix them freely:

```
Integrals I keep forgetting
\int_0^1 x^2 dx
\sum_{n=1}^{\infty} \frac{1}{n^2}
Remember to check the bounds before substituting.
```

**3. Straight from the clipboard**, if you just want to convert something
quickly. Copy the text, then:

```bash
pbpaste | python3 -m nspiremath convert -
```

That writes `notes.tns` into whatever folder you are currently in.

## Use it

In cases 1 and 2 the output lands **next to your input file**, keeping its
name: `calc-notes.docx` gives you `calc-notes.tns`, `calc-notes.nspire.txt`
and `calc-notes.report.md`. Your original is never modified. Add `-o
~/Desktop/out` to put them somewhere else.

Read the report before you trust the output.

One-off expressions, to check how something converts:

```bash
python3 -m nspiremath expr '\int_0^1 x^2 dx'
python3 -m nspiremath expr '\sum_{n=1}^{\infty} \frac{1}{n^2}'
```

Useful flags:

| Flag | Effect |
|---|---|
| `-o DIR` | write output somewhere else |
| `-t "Title"` | title shown on the calculator |
| `--emit tns,text,python,report` | pick outputs (`all` for everything) |
| `--all-math` | treat every line of a text file as mathematics |
| `--euler` | turn a bare `e` into Nspire's Euler number `ℯ` |
| `--imaginary` | turn a bare `i` into Nspire's imaginary unit `ⅈ` |
| `--python-page` | build the `.tns` as a Python page instead of a Lua one |

## Getting the file onto the calculator

A MacBook Air has USB-C only, and the CX II ships with a USB-A to mini-B
cable, so you will need an adapter or hub. It must be a **data** cable.

### Route 1 — browser, nothing to install (easiest)

1. Plug the calculator in and switch it on.
2. Open **<https://nspireconnect.ti.com/>** in Chrome or Edge (it uses WebUSB,
   so Safari will not work).
3. Allow the browser to talk to the calculator, then drag `notes.tns` into
   the file list.

There is a helper that checks the USB connection and opens this for you:

```bash
./bin/send-to-nspire.sh notes.tns
```

### Route 2 — TI-Nspire software

TI-Nspire CX Student / Teacher Software **v5.0 or later** (earlier versions
do not recognise a CX II). Open the Documents Workspace and drag the file
onto the handheld, or use *File ▸ Save to Handheld*.

### Route 3 — real, evaluable Math Boxes

The `.tns` this tool builds is a **reader**: it displays your notes, and you
can scroll them, but you cannot put the cursor in an expression and press
enter. If you want maths the calculator will actually *evaluate*, use the
`.txt` output:

1. Open TI-Nspire software (Route 2) and make a new document with a **Notes**
   page.
2. Copy a line from the `-- expressions only --` section at the bottom of
   `notes.nspire.txt`.
3. In the Notes page press **ctrl+M** to insert a Math Box and paste into it.
4. Repeat, save, and transfer as in Route 2.

This is more work, but every expression becomes live maths. The expression
list at the end of the `.nspire.txt` exists precisely for this.

## Using it on the calculator

The generated `.tns` opens on a single page showing your notes:

| Key | Action |
|---|---|
| ▲ ▼ or `8` `2` | scroll a line |
| ◀ ▶ or `9` `3` | scroll a page |
| `+` `-` | text size |
| `0` | back to the top |

## What converts

| You wrote | On the calculator |
|---|---|
| `x^2`, `x^{n+1}` | `x^2`, `x^(n+1)` |
| `\frac{a+b}{c}` | `(a+b)/c` |
| `\frac{1}{2}x` | `(1/2)x` |
| `\sqrt{x^2+y^2}` | `√(x^2+y^2)` |
| `\sqrt[3]{8}` | `root(8,3)` |
| `\int_0^1 x^2\,dx` | `∫(x^2,x,0,1)` |
| `\int \sin(x)\,dx` | `∫(sin(x),x)` |
| `\sum_{n=1}^{\infty}\frac{1}{n^2}` | `∑(1/n^2,n,1,∞)` |
| `\prod_{k=1}^{N} k` | `∏(k,k,1,N)` |
| `\lim_{x\to 0}\frac{\sin x}{x}` | `lim(sin(x)/x,x,0)` |
| `\log_2 8`, `\ln x` | `log(8,2)`, `ln(x)` |
| `\sin^2\theta` | `sin(θ)^2` |
| `|x-3| \le 5` | `abs(x-3)≤5` |
| `\binom{n}{k}` | `nCr(n,k)` |
| `\begin{bmatrix}1&2\\3&4\end{bmatrix}` | `[[1,2][3,4]]` |
| `\alpha \beta \pi \theta` | `α β π θ` |
| `\infty`, `\pm`, `\ne`, `\approx` | `∞`, `±`, `≠`, `≈` |

Word equations go through the same path: the `.docx` is unzipped, Word's
OMML equation markup is turned into LaTeX, and that is converted as above.
Prose around an inline equation is kept, so a sentence reads normally.

**PDFs are treated as reading material**, not as expressions to evaluate.
A study guide or revision sheet usually already writes its maths in compact
notation (`∫√(1 + (dy/dx)²) dx`), so that text is kept as it stands —
converting it would risk mangling it. What the reader does do is recover the
structure: headings are found by font size, a wrapped line is rejoined to
the one above it by measuring the vertical gap, bullets keep their markers,
and tables are flattened to one `label: rule` line each so they fit a narrow
screen. Characters the handheld's font lacks — superscript `ᵖ`, subscript
`ₙ`, `½`, curly quotes, the typographic minus — are rewritten as `^p`, `_n`,
`1/2`, `'` and `-`. Glyphs it does have (`∫ ∑ √ π θ ∞ ≤ ≥ ≠ ± ·` and Greek)
are left alone.

## What it cannot do, and will tell you about

The report lists everything it was unsure of. The recurring ones:

- **Derivatives.** `\frac{d}{dx}f` comes out as `d/dx(f(x))`, which is a
  placeholder — TI-Nspire has no typeable text form for a derivative. Enter
  it on the calculator with the derivative template (*Calculus ▸ Derivative*).
- **Subscripts.** `a_1` becomes `a1`, because plain text has no subscript.
  Fine for reading; rename if you care.
- **`e` and `i`.** Left as ordinary letters, since they are usually variables.
  `--euler` / `--imaginary` convert them to Nspire's dedicated symbols.
- **Where a sum or integral ends.** `\int x^2 + 1\,dx` is read as
  `∫(x^2+1,x)` — everything up to the `dx` is the integrand. It does stop
  at a relation, so `\sum a_n = b` is `∑(...)=b` and not a sum of `a_n = b`.
  Bracket the integrand if you mean something else.
- **Legacy `.doc`.** Not supported; re-save as `.docx` in Word.
- **Scanned PDFs.** No text layer means nothing to read; OCR it first.
- **Set notation, logic symbols** (`∪`, `∈`, `∀`, …) pass through as glyphs
  with a warning, since the Nspire has no operators for them.

## Looking inside a .tns

```bash
python3 -m nspiremath inspect notes.tns -v
```

This decodes the container and prints the XML. It works on files from
anywhere, not just ones this tool made, which is handy if you want to see
how a document you built in TI's software is structured.

You can also wrap your own Lua script as a document:

```bash
python3 -m nspiremath lua myscript.lua -o myscript.tns
```

## How the .tns format works

Worked out by reading [Luna](https://github.com/ndless-nspire/Luna)'s source;
see `NOTICE.md`. A `.tns` is a ZIP variant with TI magic numbers (`*TIMLP`
for the first local header, `TIPD` for the end record). Each `*.xml` member
is stored as:

```
TIEN header (40 bytes) ‖ doccrypt( raw_deflate( packed_xml ) )
```

`packed_xml` is `TIXC0100-1.0?>` followed by the XML with every closing tag
`</foo>` replaced by two bytes, `0x0E` and the index of the matching opening
tag, and with non-ASCII characters in TI's own escape encoding. `doccrypt`
XORs the stream with 3DES-EDE-encrypted counter blocks, so it is its own
inverse.

`nspiremath/tns.py` implements both directions.

One catch: TI's XML also substitutes tokens for certain well-known strings,
so `urn:TI.Problem` can appear as `urn:TI.P\xa8_[\x1f\n` and `10000` as
`\xf1\x00\x00\xff`. A readable plain-ASCII rewrite of those is rejected by
the handheld, so the page builders assemble documents from Luna's verified
byte sequences and substitute only the script. The written `.tns` is
byte-for-byte identical to Luna's, which the tests assert for both the Lua
and the Python page.

## Tests

```bash
make test
```

65 tests. They cover the expression conversion table, the `.tns` packing
and container round-trip, Unicode preservation (including characters outside
the BMP), and extraction from a real Word `.docx` built by
`examples/make_sample_docx.py`.

One test is worth singling out: if Luna is installed, `TestAgainstLuna`
asserts that this project's `.tns` output is **byte-for-byte identical** to
Luna's for the same input. It is skipped when Luna is absent.

```bash
cargo install luna-nspire     # optional, only to run that test
make test
```

## Honest status

- The converter, the `.tns` reader and writer, and the Word and PDF
  extraction are all tested here, and the writer matches Luna byte for byte
  on both the Lua and the Python page.
- An earlier version built the problem XML as readable plain ASCII, and a
  real CX II rejected it with "an error was found in the format of this
  document". TI's tokenised strings turned out to be load-bearing. The
  builders now reproduce Luna's verified bytes exactly.
- Beyond that rejection, **the generated `.tns` has not been confirmed
  opening on a physical CX II** — I have no handheld here. If one is
  rejected, `inspect` a working `.tns` of your own and compare.
- The Lua viewer page uses the document Lua scripting that the Nspire has
  supported since OS 3.0; it is a standard feature and needs no jailbreak.

## Layout

```
nspiremath/
  symbols.py     LaTeX → Nspire symbol, function and Greek tables
  latexparse.py  LaTeX tokeniser and parser → AST
  nspire.py      AST → TI-Nspire syntax, with precedence and warnings
  omml.py        Word equation markup (OMML) → LaTeX
  pdf.py         PDF text layer → headings, bullets and tables
  textnorm.py    fold typographic Unicode into displayable forms
  extract.py     .docx / .pdf / .tex / .md / .txt → blocks of prose and maths
  convert.py     blocks → the four output shapes
  tns.py         .tns container: pack, encrypt, write, read
  viewer.lua     the notes viewer that runs on the calculator
  cli.py         command line
examples/        a sample .tex and a generator for a sample .docx
bin/             macOS transfer helper
tests/
```
