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

### A bug found in Luna 2.1.0

Luna 2.1.0 mis-decodes multi-byte UTF-8 when packing XML: in
`utf8_to_unicode` the leading byte's bits are not shifted into place, so
every non-ASCII character is corrupted. Its baked-in `LUA_HEADER` is
affected too, and decodes to `urn:TI.P¨_[` rather than `urn:TI.Problem`.
This project does not use that header and implements the encoding correctly,
which is why it writes `.tns` files directly rather than shelling out.

## TI-Nspire

TI-Nspire is a trademark of Texas Instruments. This project is not
affiliated with or endorsed by Texas Instruments.
