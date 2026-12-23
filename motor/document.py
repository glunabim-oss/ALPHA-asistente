"""Generador local de borradores de actas en Word, sin dependencias."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape
from datetime import date
import re


def paragraph(text, size=23, color="18314B", bold=False, space=100):
    text = escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text))
    strong = "<w:b/>" if bold else ""
    return (f'<w:p><w:pPr><w:spacing w:after="{space}" w:line="300"/></w:pPr><w:r>'
            f'<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>{strong}<w:color w:val="{color}"/>'
            f'<w:sz w:val="{size}"/></w:rPr><w:t xml:space="preserve">{text}</w:t></w:r></w:p>')


def word(project, body, title="Acta de coordinación", note="Borrador para revisión"):
    parts = [paragraph("ALPHA     /     GELA Engineering Lab", 20, "126B85", True, 360),
             paragraph(title, 40, bold=True),
             paragraph(project, 28, "1460A0", True, 120),
             paragraph(note + "     •     Generado el " + date.today().strftime("%d/%m/%Y"),
                       19, "556E84", False, 320)]
    for line in body.splitlines():
        heading = line.lower().strip(" :#*") in ("acuerdos", "pendientes", "propuestas", "antecedentes") or line.startswith("TRAMO ")
        parts.append(paragraph(line.strip("#*") if heading else line,
                               26 if heading else 23, "126B85" if heading else "18314B", heading))
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           + "".join(parts) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
           '<w:pgMar w:top="1300" w:right="1300" w:bottom="1300" w:left="1300" w:header="600" w:footer="600" w:gutter="0"/>'
           '</w:sectPr></w:body></w:document>')
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", doc)
    return buf.getvalue()

