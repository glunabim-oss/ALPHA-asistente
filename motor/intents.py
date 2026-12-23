"""Qué pidió la persona. Reglas cerradas y deterministas: aquí no entra el modelo.

Una frase mal oída no debe poder ejecutar nada raro, así que la decisión de qué
hacer no se delega en el modelo. Esta lista es fija, se lee entera y se prueba.
"""
from dataclasses import dataclass
import re
import unicodedata

# «un» y «una» faltan a propósito: casi siempre son artículos, y colarlos como
# el número 1 corre todos los valores de una orden («un ducto de 1395…»).
UNITS = {"cero": 0, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
         "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13,
         "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18,
         "diecinueve": 19, "veinte": 20, "veintiuno": 21, "veintiun": 21, "veintiuna": 21,
         "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
         "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
         "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
         "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200,
         "doscientas": 200, "trescientos": 300, "trescientas": 300, "cuatrocientos": 400,
         "cuatrocientas": 400, "quinientos": 500, "quinientas": 500, "seiscientos": 600,
         "seiscientas": 600, "setecientos": 700, "setecientas": 700, "ochocientos": 800,
         "ochocientas": 800, "novecientos": 900, "novecientas": 900, "mil": 1000}
NOTE_MARKS = ("guarda una nota", "agrega una nota", "nueva nota", "toma nota", "apunta", "anota")
PROJECT_MARKS = ("abre el proyecto", "abreme el proyecto", "cambia al proyecto",
                 "pasa al proyecto", "abrir el proyecto", "cambiar al proyecto",
                 "abre proyecto", "cambia a", "abre")
# Órdenes que no se aceptan dictadas: una palabra mal oída no puede borrar ni cerrar.
GUARDED = ("borra", "borrar", "borres", "elimina", "eliminar", "limpia", "cierra", "cerrar",
           "cierrate", "apaga", "apagate", "apagar")
FILLER = re.compile(r"^[\s:,.-]*(?:que\b|lo siguiente\b|esto\b|esta\b)?[\s:,.-]*", re.IGNORECASE)


@dataclass(frozen=True)
class Intent:
    kind: str
    values: tuple = ()
    text: str = ""


def normalize(heard: str):
    """Texto sin tildes ni signos, y de dónde salió cada letra del original.

    El mapa permite recortar la nota sobre el texto tal cual se dijo, de modo que
    «VEX-03» siga siendo «VEX-03» y no «vex 03».
    """
    flat, source = [], []
    for position, letter in enumerate(heard.lower()):
        for piece in unicodedata.normalize("NFD", letter):
            if unicodedata.category(piece) == "Mn":
                continue
            flat.append(piece if (piece.isalnum() or piece in " ,.") else " ")
            source.append(position)
    return "".join(flat), source


def tokens(flat: str) -> list[str]:
    """Palabras y números. Un decimal dictado («1395,5») es un solo número, no dos."""
    return re.findall(r"\d+[.,]\d+|\d+|[a-zñ]+", flat)


def numbers(words: list[str]) -> list[float]:
    """Los números dictados, en orden. Admite cifras y palabras, mezcladas o no."""
    found, total, current, started = [], 0, 0, False

    def close():
        nonlocal total, current, started
        if started:
            found.append(float(total + current))
        total, current, started = 0, 0, False

    for index, word in enumerate(words):
        if re.fullmatch(r"\d{1,8}(?:[.,]\d{1,4})?", word):
            close()                                  # una cifra ya es un número completo
            found.append(float(word.replace(",", ".")))
            continue
        if word == "y" and started and index + 1 < len(words) and words[index + 1] in UNITS:
            continue                                 # «noventa y cinco» es un solo número
        value = UNITS.get(word)
        if value is None:
            close()
            continue
        started = True
        if value == 1000:
            total += max(current, 1) * 1000
            current = 0
        elif value == 100:
            current = max(current, 1) * 100
        else:
            current += value
    close()
    return found


def tail(heard: str, flat: str, source: list[int], marks: tuple) -> str:
    """Lo dicho después de la orden, recortado del texto original y sin muletillas."""
    best = None
    for mark in marks:
        found = re.search(r"(?:^|\s)" + re.escape(mark) + r"(?=\s|$)", flat)
        # La marca más temprana, y entre las que empiezan igual, la más larga:
        # «abre el proyecto X» no puede quedarse en «abre» y devolver el resto entero.
        if found and (best is None or (found.start(), -found.end()) < best[0]):
            best = ((found.start(), -found.end()), found.end())
    if best is None or best[1] >= len(source):
        return ""
    rest = heard[source[best[1]]:]
    return FILLER.sub("", rest, count=1).strip(" ,.:;-")


def read(heard: str):
    """La orden que se reconoce, o None si esto es conversación y no una orden."""
    flat, source = normalize(heard)
    words = tokens(flat)
    if not words:
        return None

    # Guardar una nota va primero: «apunta que hay que borrar el filtro» es una nota.
    if any(re.search(r"(?:^|\s)" + mark + r"(?=\s|$)", flat) for mark in NOTE_MARKS):
        note = tail(heard, flat, source, NOTE_MARKS)
        return Intent("note", text=note) if note else Intent("note_empty")

    if "velocidad" in words:
        values = numbers(words)
        if len(values) >= 3:
            return Intent("duct", tuple(values[:3]))
        # Sin los tres datos solo se pregunta si hablaba de un ducto; si no, es conversación.
        if any(word in words for word in ("ducto", "ductos", "conducto", "conductos")):
            return Intent("duct_short")

    if "notas" in words and any(word in words for word in
                                ("lee", "leeme", "leer", "dime", "dame", "cuales", "que", "mis",
                                 "repasa", "recuerdame")):
        return Intent("notes")

    if "proyecto" in words:
        if any(word in words for word in ("abre", "abreme", "cambia", "pasa", "abrir", "cambiar")):
            name = tail(heard, flat, source, PROJECT_MARKS)
            return Intent("project_open", text=name) if name else Intent("project_which")
        if any(word in words for word in ("cual", "cuales", "que", "donde", "estoy", "abierto")):
            return Intent("project_which")

    # Sólo si manda la frase: «borra» dentro de una nota ya quedó atrás.
    if any(word in GUARDED for word in words[:2]):
        return Intent("guarded")
    return None
