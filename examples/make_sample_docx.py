#!/usr/bin/env python3
"""Build examples/sample.docx: a Word file with real Word equations (OMML).

Word stores equations as OMML, so a fixture with hand-written OMML exercises
the same path a real document does.
"""
import os
import zipfile

CT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""


def r(t):
    return '<m:r><m:t>%s</m:t></m:r>' % t


def run(t):
    return '<w:r><w:t xml:space="preserve">%s</w:t></w:r>' % t


def omath(inner):
    return '<m:oMath>%s</m:oMath>' % inner


def para(inner, style=None):
    ppr = '<w:pPr><w:pStyle w:val="%s"/></w:pPr>' % style if style else ""
    return "<w:p>%s%s</w:p>" % (ppr, inner)


def sup(base, e):
    return '<m:sSup><m:e>%s</m:e><m:sup>%s</m:sup></m:sSup>' % (base, e)


def frac(n, d):
    return '<m:f><m:num>%s</m:num><m:den>%s</m:den></m:f>' % (n, d)


def nary(ch, lo, hi, body):
    return ('<m:nary><m:naryPr><m:chr m:val="%s"/>'
            '<m:limLoc m:val="subSup"/></m:naryPr>'
            '<m:sub>%s</m:sub><m:sup>%s</m:sup><m:e>%s</m:e></m:nary>'
            % (ch, lo, hi, body))


def rad(body, deg=None):
    if deg is None:
        return ('<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr>'
                '<m:deg></m:deg><m:e>%s</m:e></m:rad>' % body)
    return '<m:rad><m:deg>%s</m:deg><m:e>%s</m:e></m:rad>' % (deg, body)


def delim(body):
    return ('<m:d><m:dPr><m:begChr m:val="("/><m:endChr m:val=")"/></m:dPr>'
            '<m:e>%s</m:e></m:d>' % body)


BODY = "".join([
    para(run("Calculus revision sheet"), "Title"),

    para(run("Definite integrals"), "Heading1"),
    para(run("The area under the parabola between 0 and 1 is ") +
         omath(nary("∫", r("0"), r("1"), sup(r("x"), r("2")) + r("dx"))) +
         run(", which evaluates to one third.")),
    para(omath(nary("∫", r("a"), r("b"), frac(r("1"), r("x")) + r("dx")))),

    para(run("Series"), "Heading1"),
    para(omath(nary("∑", r("n=1"), r("∞"),
                    frac(r("1"), sup(r("n"), r("2")))))),
    para(run("Products behave similarly: ") +
         omath(nary("∏", r("k=1"), r("N"), r("k")))),

    para(run("Roots and powers"), "Heading1"),
    para(omath(rad(sup(r("x"), r("2")) + r("+") + sup(r("y"), r("2"))))),
    para(omath(rad(r("8"), r("3")))),
    para(omath(sup(delim(frac(r("x"), r("y"))), r("2")))),

    para(run("Trigonometry"), "Heading1"),
    para(omath('<m:func><m:fName><m:r><m:t>sin</m:t></m:r></m:fName>'
               '<m:e><m:r><m:t>θ</m:t></m:r></m:e></m:func>' +
               r("+") +
               '<m:func><m:fName><m:r><m:t>cos</m:t></m:r></m:fName>'
               '<m:e><m:r><m:t>θ</m:t></m:r></m:e></m:func>' +
               r("≤1.5"))),
    para(omath('<m:limLow><m:e><m:r><m:t>lim</m:t></m:r></m:e>'
               '<m:lim><m:r><m:t>x→0</m:t></m:r></m:lim></m:limLow>' +
               frac('<m:func><m:fName><m:r><m:t>sin</m:t></m:r></m:fName>'
                    '<m:e><m:r><m:t>x</m:t></m:r></m:e></m:func>', r("x")))),

    para(run("Matrices"), "Heading1"),
    para(omath('<m:m><m:mr><m:e>%s</m:e><m:e>%s</m:e></m:mr>'
               '<m:mr><m:e>%s</m:e><m:e>%s</m:e></m:mr></m:m>'
               % (r("1"), r("2"), r("3"), r("4")))),
])

DOC = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<w:document '
       'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
       'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
       '<w:body>' + BODY + "</w:body></w:document>")


def main():
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "sample.docx")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/document.xml", DOC)
    print("wrote", out)


if __name__ == "__main__":
    main()
