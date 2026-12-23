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
# Unidad -> magnitud canónica: caudal en m³/h, medida en mm, presión en Pa.
# Se prueban de la más larga a la más corta, o «metros» se comería «metros por segundo».
UNITS_OF = (
    (("metros", "cubicos", "por", "hora"), "flow", 1.0, "metros cúbicos por hora"),
    (("metros", "cubicos", "hora"), "flow", 1.0, "metros cúbicos por hora"),
    (("pies", "cubicos", "por", "minuto"), "flow", 1.699011, "pies cúbicos por minuto"),
    (("litros", "por", "segundo"), "flow", 3.6, "litros por segundo"),
    (("m3", "h"), "flow", 1.0, "metros cúbicos por hora"),
    (("m3",), "flow", 1.0, "metros cúbicos por hora"),
    (("cfm",), "flow", 1.699011, "pies cúbicos por minuto"),
    (("metros", "por", "segundo"), "speed", 1.0, "metros por segundo"),
    (("milimetros", "de", "columna", "de", "agua"), "pressure", 9.80665,
     "milímetros de columna de agua"),
    (("mmca",), "pressure", 9.80665, "milímetros de columna de agua"),
    (("pascales",), "pressure", 1.0, "pascales"),
    (("milimetros",), "length", 1.0, "milímetros"),
    (("centimetros",), "length", 10.0, "centímetros"),
    (("pulgadas",), "length", 25.4, "pulgadas"),
    (("metros",), "length", 1000.0, "metros"),
    (("mm",), "length", 1.0, "milímetros"),
    (("cm",), "length", 10.0, "centímetros"),
)
ROUND = ("redondo", "redonda", "circular", "diametro")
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
    unit: str = ""          # qué magnitud se convierte
    factor: float = 1.0     # cuánto vale una unidad de destino en la canónica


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


def spans(words: list[str]) -> list[tuple]:
    """Cada número dictado y dónde empieza y acaba, para saber qué unidad lo sigue."""
    found, total, current, start = [], 0, 0, None

    def close(end):
        nonlocal total, current, start
        if start is not None:
            found.append((float(total + current), start, end))
        total, current, start = 0, 0, None

    for index, word in enumerate(words):
        if re.fullmatch(r"\d{1,8}(?:[.,]\d{1,4})?", word):
            close(index)                             # una cifra ya es un número completo
            found.append((float(word.replace(",", ".")), index, index + 1))
            continue
        if word == "y" and start is not None and index + 1 < len(words) \
                and words[index + 1] in UNITS:
            continue                                 # «noventa y cinco» es un solo número
        value = UNITS.get(word)
        if value is None:
            close(index)
            continue
        if start is None:
            start = index
        if value == 1000:
            total += max(current, 1) * 1000
            current = 0
        elif value == 100:
            current = max(current, 1) * 100
        else:
            current += value
    close(len(words))
    return found


def numbers(words: list[str]) -> list[float]:
    """Los números dictados, en orden. Admite cifras y palabras, mezcladas o no."""
    return [value for value, _, _ in spans(words)]


def unit_at(words: list[str], index: int):
    """La unidad que empieza en esa palabra, si la hay."""
    for names, kind, factor, spoken in UNITS_OF:
        if tuple(words[index:index + len(names)]) == names:
            return kind, factor, spoken, len(names)
    return None


def measures(words: list[str]) -> tuple:
    """Los números con la unidad que los acompaña, y las unidades dichas sin número.

    Así manda la unidad y no el orden: «300 por 300 con 1395 metros cúbicos por hora»
    tiene que dar lo mismo que «1395 por 300 por 300».
    """
    taken, measured = set(), []
    for value, start, end in spans(words):
        taken.update(range(start, end))
        unit = unit_at(words, end)
        if unit:
            kind, factor, spoken, length = unit
            measured.append((value * factor, kind, spoken))
            taken.update(range(end, end + length))
        else:
            measured.append((value, "", ""))
    targets, index = [], 0
    while index < len(words):
        unit = unit_at(words, index) if index not in taken else None
        if unit:
            targets.append(unit[:3])
            index += unit[3]
        else:
            index += 1
    return measured, targets


class Pool:
    """Los números de la frase, que se van tomando según hagan falta."""

    def __init__(self, measured):
        self.items = [[value, kind] for value, kind, _ in measured]

    def take(self, kind):
        """Uno de esa magnitud; si no se dijo la unidad, el siguiente número suelto."""
        return self._pull(lambda item: item[1] == kind) or self._pull(lambda i: i[1] == "")

    def take_any(self, *kinds):
        """El siguiente número que sirva, en el orden en que se dijo."""
        return self._pull(lambda item: item[1] in kinds)

    def _pull(self, fits):
        for item in self.items:
            if fits(item):
                self.items.remove(item)
                return item[0]
        return None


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
    joined = " ".join(words)

    # Guardar una nota va primero: «apunta que hay que borrar el filtro» es una nota.
    if any(re.search(r"(?:^|\s)" + mark + r"(?=\s|$)", flat) for mark in NOTE_MARKS):
        note = tail(heard, flat, source, NOTE_MARKS)
        return Intent("note", text=note) if note else Intent("note_empty")

    if any(mark in joined for mark in ("que puedes hacer", "que sabes hacer", "que ordenes",
                                       "que te puedo pedir", "para que sirves", "ayuda")):
        return Intent("help")

    if any(word in ("repite", "repitelo", "repiteme", "repitemelo") for word in words) \
            or "otra vez" in joined:
        return Intent("repeat")

    measured, targets = measures(words)
    round_duct = any(word in words for word in ROUND)

    if "equivalente" in words:
        pool = Pool(measured)
        sides = [pool.take_any("length", ""), pool.take_any("length", "")]
        if all(side is not None for side in sides):
            return Intent("equivalent", tuple(sides))
        return Intent("equivalent_short")

    if any(word in words for word in ("seccion", "medida", "medidas", "tamaño", "necesito")):
        pool = Pool(measured)
        flow, speed = pool.take("flow"), pool.take("speed")
        if flow is not None and speed is not None:
            return Intent("section", (flow, speed))

    if "caudal" in words and "velocidad" not in words:
        pool = Pool(measured)
        speed = pool.take("speed")
        sides = [pool.take_any("length", ""), pool.take_any("length", "")]
        if speed is not None and sides[0] is not None:
            if round_duct or sides[1] is None:
                return Intent("flow_round", (speed, sides[0]))
            return Intent("flow_rect", (speed, sides[0], sides[1]))
        # Sin medidas puede valer el ducto del que se venía hablando.
        return Intent("flow_short", (speed,) if speed is not None else ())

    if "velocidad" in words:
        pool = Pool(measured)
        flow = pool.take("flow")
        sides = [pool.take_any("length", ""), pool.take_any("length", "")]
        if flow is not None and sides[0] is not None:
            if round_duct or sides[1] is None:
                return Intent("duct_round", (flow, sides[0]))
            return Intent("duct", (flow, sides[0], sides[1]))
        # Sin los datos solo se pregunta si hablaba de un ducto; si no, es conversación.
        if flow is not None or any(word in words for word in
                                   ("ducto", "ductos", "conducto", "conductos")):
            return Intent("duct_short", (flow,) if flow is not None else ())

    # Convertir: se dijo una medida y una unidad suelta a la que llevarla.
    for kind, factor, spoken in targets:
        value = Pool(measured)._pull(lambda item, k=kind: item[1] == k)
        if value is not None:
            return Intent("convert", (value,), text=spoken, unit=kind, factor=factor)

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
