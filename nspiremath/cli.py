"""Command line interface."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .convert import (convert_blocks, emit_lua, emit_python, emit_report,
                      emit_text)
from .extract import extract, extract_text
from .nspire import latex_to_nspire
from .tns import (UndecodedMember, read_tns, write_lua_tns, write_python_tns)

EMITS = ("tns", "text", "python", "report")


def _emit_list(value: str):
    want = [v for v in value.replace(" ", ",").split(",") if v]
    bad = [v for v in want if v not in EMITS + ("all",)]
    if bad:
        raise argparse.ArgumentTypeError(
            "unknown output %r; choose from %s or all"
            % (bad[0], ", ".join(EMITS)))
    return want


def _title_from(path: str, given: str | None) -> str:
    if given:
        return given
    return os.path.splitext(os.path.basename(path))[0].replace("_", " ")


def cmd_convert(a) -> int:
    from_stdin = a.input == "-"
    if from_stdin:
        src = sys.stdin.read()
        if not src.strip():
            print("error: nothing arrived on standard input", file=sys.stderr)
            return 2
        blocks = extract_text(src, is_text=True, all_math=a.all_math)
    else:
        if not os.path.exists(a.input):
            print("error: no such file: %s" % a.input, file=sys.stderr)
            return 2
        try:
            blocks = extract(a.input, all_math=a.all_math)
        except Exception as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 1
    if not blocks:
        print("error: no content found in %s" % a.input, file=sys.stderr)
        return 1

    title = a.title or ("Notes" if from_stdin
                        else _title_from(a.input, None))
    res = convert_blocks(blocks, title=title, euler=a.euler,
                         imaginary=a.imaginary)

    if from_stdin:
        outdir = a.outdir or os.getcwd()
    else:
        outdir = a.outdir or os.path.dirname(os.path.abspath(a.input))
    os.makedirs(outdir, exist_ok=True)
    stem = a.name or ("notes" if from_stdin
                      else os.path.splitext(os.path.basename(a.input))[0])
    stem = "".join(c for c in stem if c.isalnum() or c in "-_ ").strip() or "notes"

    emit = a.emit if isinstance(a.emit, list) else _emit_list(a.emit)
    emits = EMITS if "all" in emit else tuple(emit)
    written = []
    label = "(standard input)" if from_stdin else a.input
    src_real = None if from_stdin else os.path.realpath(a.input)

    def target(suffix: str) -> str:
        path = os.path.join(outdir, stem + suffix)
        if src_real is not None and os.path.realpath(path) == src_real:
            raise SystemExit(
                "error: writing %s would overwrite the input file; "
                "pass -n/--name or -o/--outdir" % path)
        return path

    if "tns" in emits:
        p = target(".tns")
        if a.python_page:
            write_python_tns(p, stem[:30] + ".py", emit_python(res))
        else:
            write_lua_tns(p, emit_lua(res))
        written.append(p)
    if "text" in emits:
        p = target(".nspire.txt")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(emit_text(res))
        written.append(p)
    if "python" in emits:
        p = target(".py")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(emit_python(res))
        written.append(p)
    if "report" in emits:
        p = target(".report.md")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(emit_report(res, label))
        written.append(p)

    n_expr = len(res.expressions)
    n_warn = len({w for _, w in res.warnings})
    print("%s: %d line(s), %d expression(s)" % (label, len(res.lines), n_expr))
    for p in written:
        print("  wrote %s" % p)
    if n_warn:
        print("  %d thing(s) to check -- see the report" % n_warn)
    return 0


def cmd_expr(a) -> int:
    out, warns = latex_to_nspire(" ".join(a.latex), euler=a.euler,
                                 imaginary=a.imaginary)
    print(out)
    for w in dict.fromkeys(warns):
        print("  ! %s" % w, file=sys.stderr)
    return 0


def cmd_inspect(a) -> int:
    try:
        members = read_tns(a.file)
    except Exception as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    if not members:
        print("no members found -- is this really a .tns file?",
              file=sys.stderr)
        return 1
    for name, content in members.items():
        if isinstance(content, UndecodedMember):
            print("=== %s === (%d bytes, not decodable: %s)"
                  % (name, len(content), content.reason))
            continue
        if isinstance(content, bytes):
            print("=== %s === (%d bytes, binary)" % (name, len(content)))
            if a.verbose:
                try:
                    print(content.decode("utf-8"))
                except UnicodeDecodeError:
                    print(content[:256].hex(" "))
            continue
        print("=== %s === (%d chars of XML)" % (name, len(content)))
        print(content if a.verbose else content[:2000])
        if not a.verbose and len(content) > 2000:
            print("... (use -v for all of it)")
    return 0


def cmd_lua(a) -> int:
    with open(a.script, encoding="utf-8") as fh:
        src = fh.read()
    out = a.output or os.path.splitext(a.script)[0] + ".tns"
    write_lua_tns(out, src)
    print("wrote %s" % out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="nspire-math",
        description="Convert Word/LaTeX/text mathematics into a TI-Nspire "
                    "CX II document.")
    p.add_argument("--version", action="version",
                   version="nspire-math " + __version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("convert", help="convert a document")
    c.add_argument("input",
                   help=".docx, .pdf, .tex, .md or .txt -- or '-' to read the text "
                        "from standard input (e.g. pbpaste | ... convert -)")
    c.add_argument("-o", "--outdir", help="where to write output")
    c.add_argument("-n", "--name", help="base name for the output files")
    c.add_argument("-t", "--title", help="title shown on the calculator")
    c.add_argument("--emit", default="tns,text,report", type=_emit_list,
                   help="comma-separated outputs to write: %s or all "
                        "(default: tns,text,report)" % ",".join(EMITS))
    c.add_argument("--python-page", action="store_true",
                   help="build the .tns as a Python page instead of a "
                        "Lua viewer page")
    c.add_argument("--all-math", action="store_true",
                   help="treat every line of a text input as mathematics")
    c.add_argument("--euler", action="store_true",
                   help="convert a bare 'e' to TI-Nspire's Euler number")
    c.add_argument("--imaginary", action="store_true",
                   help="convert a bare 'i' to TI-Nspire's imaginary unit")
    c.set_defaults(func=cmd_convert)

    e = sub.add_parser("expr", help="convert one expression and print it")
    e.add_argument("latex", nargs="+")
    e.add_argument("--euler", action="store_true")
    e.add_argument("--imaginary", action="store_true")
    e.set_defaults(func=cmd_expr)

    i = sub.add_parser("inspect", help="dump the contents of a .tns file")
    i.add_argument("file")
    i.add_argument("-v", "--verbose", action="store_true")
    i.set_defaults(func=cmd_inspect)

    l = sub.add_parser("lua", help="package a Lua script as a .tns")
    l.add_argument("script")
    l.add_argument("-o", "--output")
    l.set_defaults(func=cmd_lua)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
