# Third-party notices

## Luna (ndless-nspire/Luna)

This project's understanding of the `.tns` container format was derived by
reading the source of [Luna](https://github.com/ndless-nspire/Luna) version
2.1.0 (crate `luna-nspire`), and `nspiremath/_docxml.py` embeds a 304-byte
data constant taken verbatim from it (`DEFAULT_PROCESSED_DOCUMENT_XML` in
`src/main.rs`) — the stock `Document.xml` member that every minimal Nspire
document carries.

Luna is distributed under the GNU GPL. If you intend to redistribute this
project, check Luna's licence terms and license this project compatibly.
For purely private use this does not arise.

Luna is not required at runtime: `nspiremath/tns.py` writes `.tns` files
itself, and its output is byte-for-byte identical to Luna's for the same
input (see `tests/test_tns.py::TestAgainstLuna`).

### Two things worth recording

**TI's XML uses tokens for some strings.** Inside a problem member,
`urn:TI.Problem` can appear as `urn:TI.P\xa8_[\x1f\n`, `urn:TI.ScriptApp`
as `urn:TI.S\xac\x84\xf2*App`, and the card dimension `10000` as
`\xf1\x00\x00\xff`. These are not corruption — they are byte-identical in
the original C `luna.c` and in the Rust port, and they are what a working
document contains. A hand-written plain-ASCII equivalent is **rejected by
the handheld** ("an error was found in the format of this document"),
which is why `build_script_problem` and `build_python_problem` assemble
pages from Luna's verified byte sequences rather than from readable XML.

**Luna 2.1.0 mis-encodes non-ASCII on its XML input path.** In
`utf8_to_unicode` the leading byte's bits are not shifted into place.
Verified by experiment: an input containing `∫π` is written as
`02 2B 0F`, where TI's encoding wants `80 22 2B` and `03 C0`. This affects
only hand-written XML fed to Luna; the Lua and Python paths embed their
payload as raw UTF-8 and are unaffected. `tns.py` implements the encoding
correctly, so `inspect` reads such members properly.

## TI-Nspire

TI-Nspire is a trademark of Texas Instruments. This project is not
affiliated with or endorsed by Texas Instruments.
