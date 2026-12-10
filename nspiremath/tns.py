"""Read and write TI-Nspire .tns documents in pure Python.

The container is a ZIP variant with TI magic numbers. Each ``*.xml`` member is
stored (not deflated by the zip layer) as::

    TIEN_HEADER (40 bytes) || doccrypt( raw_deflate( packed_xml ) )

where ``packed_xml`` is::

    b"TIXC0100-1.0?>" || escape_unicode( tag_packed( xml ) )

``tag_packed`` replaces every closing tag ``</foo>`` with the two bytes
``0x0E <tagid>``, where ``tagid`` is the index assigned to the matching opening
tag (opening tags are numbered 0, 1, 2, ... in document order).  ``doccrypt``
XORs the stream with 3DES-EDE-encrypted counter blocks, so it is its own
inverse.

The format was derived from the source of Luna (ndless-nspire/Luna, 2.1.0).
Note that Luna 2.1.0 mis-decodes multi-byte UTF-8 when packing XML, which
corrupts every non-ASCII glyph -- including the integral, sum and radical
signs and the Greek letters.  ``escape_unicode`` here is the corrected
version, which is why this module writes .tns files itself rather than
shelling out to Luna.
"""

from __future__ import annotations

import struct
import zlib
from typing import Dict, List, Tuple

# --- 3DES ------------------------------------------------------------------

_CBC_KEYS = (
    bytes([0x16, 0xA7, 0xA7, 0x32, 0x68, 0xA7, 0xBA, 0x73]),
    bytes([0xD9, 0xA8, 0x86, 0xA4, 0x34, 0x45, 0x94, 0x10]),
    bytes([0x3D, 0x80, 0x8C, 0xB5, 0xDF, 0xB3, 0x80, 0x6B]),
)
_IVEC_BASE = 0x6FE21307

TIEN_HEADER = bytes([
    0x0F, 0xCE, 0xD8, 0xD2, 0x81, 0x06, 0x86, 0x5B, 0x99, 0xDD, 0xA2, 0x3D,
    0xD9, 0xE9, 0x4B, 0xD4, 0x31, 0xBB, 0x50, 0xB6, 0x4D, 0xB3, 0x29, 0x24,
    0x70, 0x60, 0x49, 0x38, 0x1C, 0x30, 0xF8, 0x99, 0x00, 0x4B, 0x92, 0x64,
    0xE4, 0x58, 0xE6, 0xBC,
])

XML_MAGIC = b"TIXC0100-1.0?>"


def _tdes_encryptor():
    """Return a function encrypting one 8-byte block with 3DES-EDE/ECB."""
    try:  # cryptography >= 43 moved TripleDES out of the main namespace
        from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES
    except ImportError:  # pragma: no cover
        from cryptography.hazmat.primitives.ciphers.algorithms import TripleDES
    from cryptography.hazmat.primitives.ciphers import Cipher, modes

    key = b"".join(_CBC_KEYS)
    cipher = Cipher(TripleDES(key), modes.ECB())

    def enc(block: bytes) -> bytes:
        e = cipher.encryptor()
        return e.update(block) + e.finalize()

    return enc


def doccrypt(data: bytes) -> bytes:
    """XOR ``data`` with the TI keystream. Self-inverse."""
    enc = _tdes_encryptor()
    out = bytearray(data)
    incr = 0
    for off in range(0, len(out), 8):
        counter = (_IVEC_BASE + incr) & 0xFFFFFFFF
        incr = 0 if incr + 1 >= 1024 else incr + 1
        ivec = b"\x00\x00\x00\x00" + struct.pack("<I", counter)
        ks = enc(ivec)
        n = min(8, len(out) - off)
        for i in range(n):
            out[off + i] ^= ks[i]
    return bytes(out)


# --- Unicode escaping ------------------------------------------------------

def escape_unicode(text: str) -> bytes:
    """Encode text in TI's XML character encoding (corrected)."""
    out = bytearray()
    for ch in text:
        cp = ord(ch)
        if cp < 0x80:
            out.append(cp)
        elif cp < 0x800:
            out.append(cp >> 8)          # 0x00..0x07
            out.append(cp & 0xFF)
        elif cp < 0x10000:
            out.append(0x80)
            out.append(cp >> 8)
            out.append(cp & 0xFF)
        else:
            out.append(0x08)
            out.append((cp >> 16) & 0xFF)
            out.append((cp >> 8) & 0xFF)
            out.append(cp & 0xFF)
    return bytes(out)


def _safe_chr(cp: int) -> str:
    if 0 <= cp < 0x110000 and not (0xD800 <= cp <= 0xDFFF):
        return chr(cp)
    return "\ufffd"


def _decode_escaped(buf: bytes, i: int) -> Tuple[str, int]:
    b = buf[i]
    if b == 0x08 and i + 3 < len(buf):
        cp = (buf[i + 1] << 16) | (buf[i + 2] << 8) | buf[i + 3]
        return _safe_chr(cp), i + 4
    if b == 0x80 and i + 2 < len(buf):
        cp = (buf[i + 1] << 8) | buf[i + 2]
        return _safe_chr(cp), i + 3
    if b <= 0x07 and i + 1 < len(buf):
        cp = (b << 8) | buf[i + 1]
        return _safe_chr(cp), i + 2
    return _safe_chr(b), i + 1


# --- tag packing -----------------------------------------------------------

class TnsFormatError(Exception):
    pass


class ProcessedMember(bytes):
    """A .tns member that is already packed/deflated/encrypted.

    Stored verbatim instead of being processed again.
    """


class UndecodedMember(bytes):
    """Raw bytes of a .tns member this module could not decode."""

    def __new__(cls, data: bytes, reason: str = ""):
        obj = super().__new__(cls, data)
        obj.reason = reason
        return obj


def pack_xml(xml: str) -> bytes:
    """Pack XML into TI's compressed form (escaping + 0x0E closing tags).

    Self-closing tags are rejected: TI's reader has no representation for
    them, so every element must be written as an explicit open/close pair.
    """
    out = bytearray(XML_MAGIC)
    stack: List[int] = []
    next_id = 0
    i = 0
    n = len(xml)

    start = xml.find("<prob")
    if start < 0:
        start = xml.find("<doc")
    if start < 0:
        raise TnsFormatError("XML must contain a <prob...> or <doc...> root")
    i = start

    while i < n:
        c = xml[i]
        if c == "<":
            if xml.startswith("</", i):
                end = xml.find(">", i)
                if end < 0:
                    raise TnsFormatError("unterminated closing tag")
                if not stack:
                    raise TnsFormatError("closing tag with no matching open")
                tid = stack.pop()
                if tid >= 256:
                    out += escape_unicode(xml[i:end + 1])
                else:
                    out.append(0x0E)
                    out.append(tid)
                i = end + 1
                continue
            if xml.startswith("<!", i):
                if not xml.startswith("<![CDATA[", i):
                    raise TnsFormatError("only CDATA sections are allowed")
                end = xml.find("]]>", i)
                if end < 0:
                    raise TnsFormatError("unterminated CDATA")
                out += escape_unicode(xml[i:end + 3])
                i = end + 3
                continue
            # opening tag
            end = xml.find(">", i)
            if end < 0:
                raise TnsFormatError("unterminated opening tag")
            if xml[end - 1] == "/":
                raise TnsFormatError(
                    "self-closing tag %r is not supported by the TI reader; "
                    "write it as <t></t>" % xml[i:end + 1]
                )
            if len(stack) >= 100:
                raise TnsFormatError("element nesting deeper than 100")
            stack.append(next_id)
            next_id += 1
            out += escape_unicode(xml[i:end + 1])
            i = end + 1
            continue
        out += escape_unicode(c)
        i += 1

    if stack:
        raise TnsFormatError("%d unclosed element(s)" % len(stack))
    return bytes(out)


def unpack_xml(buf: bytes) -> str:
    """Reverse of :func:`pack_xml`."""
    if buf.startswith(XML_MAGIC):
        buf = buf[len(XML_MAGIC):]

    chars: List[str] = []
    names: Dict[int, str] = {}
    stack: List[int] = []
    next_id = 0
    i = 0
    n = len(buf)

    while i < n:
        b = buf[i]
        if b == 0x0E and i + 1 < n:
            tid = buf[i + 1]
            name = names.get(tid)
            if name is None:
                chars.append("</?%d>" % tid)
            else:
                chars.append("</%s>" % name)
            if stack and stack[-1] == tid:
                stack.pop()
            i += 2
            continue
        ch, i = _decode_escaped(buf, i)
        if ch == "<":
            # read the whole tag so we can record its name
            tag = ["<"]
            while i < n:
                c2, i = _decode_escaped(buf, i)
                tag.append(c2)
                if c2 == ">":
                    break
            text = "".join(tag)
            chars.append(text)
            if not text.startswith("<!") and not text.startswith("</"):
                name = text[1:-1].split()[0] if len(text) > 2 else ""
                names[next_id] = name
                stack.append(next_id)
                next_id += 1
            continue
        chars.append(ch)
    return _repair_cdata("".join(chars))


def _repair_cdata(text: str) -> str:
    """Re-decode CDATA bodies as UTF-8.

    Outside CDATA the bytes use TI's escape encoding, but a Lua or Python
    payload is embedded as raw UTF-8, so those bytes arrive here one-to-one
    as Latin-1 characters.  Turn them back into real text.
    """
    out = []
    pos = 0
    while True:
        start = text.find("<![CDATA[", pos)
        if start < 0:
            out.append(text[pos:])
            break
        end = text.find("]]>", start)
        if end < 0:
            out.append(text[pos:])
            break
        body = text[start + 9:end]
        try:
            fixed = body.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            fixed = body
        out.append(text[pos:start + 9])
        out.append(fixed)
        out.append("]]>")
        pos = end + 3
    return "".join(out)


# --- container -------------------------------------------------------------

_LOCAL_MAGIC_FIRST = b"*TIM" + b"LP"   # 0x4D49542A LE + 0x504C LE
_LOCAL_MAGIC_STD = b"PK\x03\x04"
_CENTRAL_MAGIC = b"PK\x01\x02"
_END_MAGIC = b"TIPD"                      # 0x44504954 LE


# zlib's detect_data_type: a stream is binary if it contains any of these
# control characters, text if it has tab/LF/CR or any byte above 31.
_BINARY_CTRL = frozenset(n for n in range(32) if (0xF3FFC07F >> n) & 1)


def _zlib_is_text(data: bytes) -> bool:
    present = set(data)
    if present & _BINARY_CTRL:
        return False
    if present & {9, 10, 13}:
        return True
    return any(b >= 32 for b in present)


def _dos_date() -> int:
    # Luna writes the epoch-ish constant produced by all-zero struct tm.
    return ((0 + 32 * (0 + 1) + 512 * 0) << 16) | 0


def encode_member(name: str, content) -> Tuple[bytes, int]:
    """Return (stored_bytes, zip_method) for one .tns member."""
    if isinstance(content, ProcessedMember):
        return bytes(content), 0x000D
    if name.lower().endswith(".xml"):
        packed = pack_xml(content) if isinstance(content, str) else content
        raw = zlib.compressobj(-1, zlib.DEFLATED, -15)   # Z_DEFAULT_COMPRESSION
        deflated = raw.compress(packed) + raw.flush()
        return TIEN_HEADER + doccrypt(deflated), 0x000D
    data = content if isinstance(content, bytes) else content.encode("utf-8")
    return data, 0x0008


def decode_member(name: str, stored: bytes, method: int):
    """Inverse of :func:`encode_member`."""
    if method == 0x000D or stored.startswith(TIEN_HEADER):
        body = stored[len(TIEN_HEADER):]
        packed = zlib.decompressobj(-15).decompress(doccrypt(body))
        if not packed.startswith(XML_MAGIC):
            raise TnsFormatError("member is not TI-packed XML")
        text = unpack_xml(packed)
        if "<prob" not in text and "<doc" not in text:
            raise TnsFormatError("decoded member does not look like XML")
        return text
    if method == 0x0008:
        return zlib.decompressobj(-15).decompress(stored)
    return stored


def write_tns(path: str, members: List[Tuple[str, object]], tiversion: int = 0x0500) -> None:
    """Write a .tns file.

    ``members`` is an ordered list of ``(name, content)``.  ``Document.xml``
    must come first.  XML content may be given as a ``str``.
    """
    blobs = []
    out = bytearray()
    central = []

    for idx, (name, content) in enumerate(members):
        data, method = encode_member(name, content)
        if method == 0x0008:
            co = zlib.compressobj(6, zlib.DEFLATED, -15)
            payload = co.compress(data) + co.flush()
            internal_attr = 1 if _zlib_is_text(data) else 0
        else:
            payload = data
            internal_attr = 0

        header_offset = len(out)
        if idx == 0:
            out += _LOCAL_MAGIC_FIRST
            out += ("%04X" % tiversion).encode("ascii")
        else:
            out += _LOCAL_MAGIC_STD

        nb = name.encode("utf-8")
        out += struct.pack("<HHH", 20, 0, method)
        out += struct.pack("<I", _dos_date())
        crc_at = len(out)
        out += struct.pack("<III", zlib.crc32(data) & 0xFFFFFFFF,
                           len(payload), len(data))
        out += struct.pack("<HH", len(nb), 0)
        out += nb
        out += payload

        struct.pack_into("<III", out, crc_at,
                         zlib.crc32(data) & 0xFFFFFFFF, len(payload), len(data))
        central.append((nb, method, zlib.crc32(data) & 0xFFFFFFFF,
                        len(payload), len(data), header_offset,
                        internal_attr))
        blobs.append(data)

    cd_offset = len(out)
    for nb, method, crc, csize, usize, off, iattr in central:
        out += _CENTRAL_MAGIC
        out += struct.pack("<HHHH", 0, 20, 0, method)
        out += struct.pack("<I", _dos_date())
        out += struct.pack("<III", crc, csize, usize)
        out += struct.pack("<HHHHH", len(nb), 0, 0, 0, iattr)
        out += struct.pack("<I", 0)
        out += struct.pack("<I", off)
        out += nb
    cd_size = len(out) - cd_offset

    out += _END_MAGIC
    out += struct.pack("<HHHH", 0, 0, len(central), len(central))
    out += struct.pack("<II", cd_size, cd_offset)
    out += struct.pack("<H", 0)

    with open(path, "wb") as fh:
        fh.write(bytes(out))


def read_tns(path: str) -> Dict[str, object]:
    """Read a .tns file, returning ``{member_name: decoded_content}``."""
    with open(path, "rb") as fh:
        buf = fh.read()

    members: Dict[str, object] = {}
    pos = 0
    first = True
    while pos < len(buf):
        if first and buf.startswith(_LOCAL_MAGIC_FIRST, pos):
            pos += len(_LOCAL_MAGIC_FIRST) + 4
        elif buf.startswith(_LOCAL_MAGIC_STD, pos):
            pos += 4
        else:
            break
        first = False
        _ver, _flag, method = struct.unpack_from("<HHH", buf, pos)
        pos += 6
        pos += 4  # dos date
        _crc, csize, _usize = struct.unpack_from("<III", buf, pos)
        pos += 12
        nlen, elen = struct.unpack_from("<HH", buf, pos)
        pos += 4
        name = buf[pos:pos + nlen].decode("utf-8", "replace")
        pos += nlen + elen
        payload = buf[pos:pos + csize]
        pos += csize
        if method == 0x0008:
            try:
                payload = zlib.decompressobj(-15).decompress(payload)
            except zlib.error:
                pass
            members[name] = payload
        else:
            try:
                members[name] = decode_member(name, payload, method)
            except Exception as exc:
                # Members captured from TI-produced documents (notably the
                # stock Document.xml) do not decode with this scheme.
                members[name] = UndecodedMember(payload, str(exc))
    return members


# --- problem builders ------------------------------------------------------

PROB_OPEN = ('<prob xmlns="urn:TI.Problem" ver="1.0" pbname="">'
             '<sym></sym>'
             '<card clay="0" h1="10000" h2="10000" w1="10000" w2="10000">'
             '<isDummyCard>0</isDummyCard>'
             '<flag>0</flag>')
PROB_CLOSE = "</card></prob>"


def _cdata(text: str) -> str:
    """Wrap text in CDATA, splitting any literal ']]>' that would end it."""
    return "<![CDATA[" + text.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def build_script_problem(lua_source: str) -> bytes:
    """A packed ProblemN.xml holding one Lua (TI.ScriptApp) page.

    Returns the already-packed bytes rather than XML text: the handheld does
    not reliably accept a plain-ASCII rewrite of TI's tokenised strings, so
    the page is assembled from Luna's verified header and footer with only
    the script substituted.
    """
    from ._headers import LUA_FOOTER, LUA_HEADER
    body = lua_source.encode("utf-8").replace(b"]]>", b"]]]]><![CDATA[>")
    return LUA_HEADER + body + LUA_FOOTER


def build_python_problem(script_name: str) -> bytes:
    """A packed ProblemN.xml pointing at a bundled .py file."""
    from ._headers import PY_FOOTER, PY_HEADER
    if len(script_name) > 240:
        raise ValueError("Python script names are limited to 240 characters")
    return PY_HEADER + script_name.encode("utf-8") + PY_FOOTER


def write_lua_tns(path: str, lua_source: str) -> None:
    """Write a .tns whose single page is a Lua script."""
    from ._docxml import DOCUMENT_XML
    write_tns(path, [
        ("Document.xml", DOCUMENT_XML),
        ("Problem1.xml", build_script_problem(lua_source)),
    ])


def write_python_tns(path: str, script_name: str, source: str) -> None:
    """Write a .tns bundling a Python script for the CX II Python editor."""
    from ._docxml import DOCUMENT_XML
    if not script_name.endswith(".py"):
        script_name += ".py"
    write_tns(path, [
        ("Document.xml", DOCUMENT_XML),
        ("Problem1.xml", build_python_problem(script_name)),
        (script_name, source.encode("utf-8")),
    ])
