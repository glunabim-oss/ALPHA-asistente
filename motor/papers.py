"""Leer un documento que arrastras a un proyecto.

Lo que ALPHA sabía lo habías escrito tú a mano. Un ingeniero tiene la información en
archivos: una especificación, una hoja de datos, un correo guardado.

Aquí no se adivina nada. Si un archivo no se puede leer con seguridad, se dice y no se
guarda: un documento mal leído entra luego en las respuestas como si fuera tuyo.
"""
import re
import zipfile
from io import BytesIO

from .contracts import Problem

TEXT_LIMIT = 200_000
# Word moderno es un zip con el texto dentro de un XML: se lee entero y sin adivinar.
DOCX = "word/document.xml"
PDF = b"%PDF"


def read(data: bytes) -> str:
    """El texto de un documento. Falla claro antes que devolver algo dudoso."""
    if not data:
        raise Problem("Ese archivo está vacío.", "PAPER_EMPTY")
    if data.startswith(PDF):
        raise Problem("ALPHA todavía no lee PDF. Guárdalo como texto o como Word (.docx) "
                      "y vuelve a arrastrarlo.", "PAPER_PDF")
    if data[:2] == b"PK":
        return _word(data)
    return _plain(data)


def _word(data: bytes) -> str:
    try:
        with zipfile.ZipFile(BytesIO(data)) as bundle:
            if DOCX not in bundle.namelist():
                raise Problem("Ese archivo comprimido no es un Word.", "PAPER_KIND")
            xml = bundle.read(DOCX).decode("utf-8", "replace")
    except zipfile.BadZipFile:
        raise Problem("No pude abrir ese archivo.", "PAPER_KIND") from None
    # Una sola pasada, en orden: el texto sale de los <w:t> y los saltos de los
    # cierres de párrafo. Quitar todas las etiquetas traería tambien los codigos de
    # campo (<w:instrText>), que no son texto del documento.
    out = []
    for piece in re.finditer(r"<w:t[^>]*>(.*?)</w:t>|</w:p>|<w:br[^>]*/>|<w:tab[^>]*/>",
                             xml, re.S):
        if piece.group(1) is not None:
            out.append(_entities(piece.group(1)))
        elif piece.group(0).startswith("<w:tab"):
            out.append(" ")
        else:
            out.append("\n")
    text = "".join(out)
    if not text.strip():
        raise Problem("Ese Word no tiene texto que pueda leer.", "PAPER_EMPTY")
    return _tidy(text)


def _entities(text: str) -> str:
    for mark, letter in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'),
                         ("&apos;", "'"), ("&amp;", "&")):
        text = text.replace(mark, letter)
    return text


def _plain(data: bytes) -> str:
    if b"\x00" in data[:4096]:
        raise Problem("Eso no es un documento de texto.", "PAPER_KIND")
    for how in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return _tidy(data.decode(how))
        except UnicodeDecodeError:
            continue
    raise Problem("No pude leer ese archivo como texto.", "PAPER_KIND")


def _tidy(text: str) -> str:
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    # Caracteres de control que no son saltos: no aportan y ensucian la búsqueda.
    text = "".join(c for c in text if c == "\n" or c >= " ")
    text = re.sub(r"[ \u00a0]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:TEXT_LIMIT]
