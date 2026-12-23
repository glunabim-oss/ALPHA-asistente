"""Lo que tienes pendiente. Guardado en el proyecto, con fecha solo si la dijiste.

La regla que manda aquí: una fecha nunca se adivina. Si lo dicho no encaja con una de
las formas reconocidas, el pendiente se guarda sin fecha y ALPHA lo dice. Inventar un
vencimiento es peor que no tener ninguno, porque parece un dato.
"""
import re
from datetime import date, timedelta

from .context import DAYS, MONTHS

TEXT_LIMIT = 300
ALOUD = 6
WEEKDAYS = {day: number for number, day in enumerate(DAYS)}
WEEKDAYS["miercoles"] = 2
WEEKDAYS["sabado"] = 5
MONTH_NUMBER = {month: number for number, month in enumerate(MONTHS, 1)}


def due(words: str, today: date | None = None):
    """La fecha que se dijo y el texto sin ella, o (None, texto) si no se dijo ninguna.

    Devuelve siempre el texto limpio de la expresión de fecha, para que el pendiente
    no acabe llamándose «llamar a Hidrotec el viernes» y repita la fecha al leerlo.
    """
    today = today or date.today()
    # Minúsculas letra a letra: así el texto buscado mide lo mismo que el original y
    # el recorte devuelve las palabras tal cual las escribiste, con sus mayúsculas.
    flat = "".join(c.lower() if len(c.lower()) == 1 else c for c in words)
    assert len(flat) == len(words)
    for pattern, resolve in RULES:
        for found in re.finditer(pattern, flat):
            if _about_the_past(flat, found):
                continue
            when = resolve(found, today)
            if when is None:
                continue
            rest = (_trim(words[:found.start()]) + " " + words[found.end():]).strip(" ,.")
            return when, " ".join(rest.split())
    return None, " ".join(words.split())


HANGING = ("de", "del", "para", "antes", "antes de", "antes del", "hasta", "a", "en", "el", "la")


def _trim(before: str) -> str:
    """Quita la preposición que queda colgando al llevarse la fecha.

    Sin esto, «preparar la reunión de mañana» se guardaría como «preparar la reunión de».
    """
    parts = before.split()
    while parts and parts[-1].lower() in HANGING:
        parts.pop()
    return " ".join(parts)


def _about_the_past(flat, found) -> bool:
    """«El informe del lunes pasado» habla de algo que ya fue, no de un vencimiento.

    Poner ahí la fecha del próximo lunes sería inventarse un plazo con cara de dato.
    """
    before = flat[:found.start()].rstrip()
    after = flat[found.end():].lstrip()
    if after.startswith(("pasado", "pasada")):
        return True
    words = before.lower().split()
    if not words or words[-1] not in ("de", "del"):
        return False
    # «Antes del viernes» es un plazo; «el acta del viernes» mira atrás.
    if len(words) > 1 and words[-2] in ("antes", "hasta", "para", "desde"):
        return False
    # «De» a secas solo estorba delante de un día de la semana: «la reunión de mañana»
    # sí es mañana, pero «el acta del viernes» no vence el viernes.
    return words[-1] == "del" or bool(found.groupdict().get("day"))


def _weekday(found, today):
    """El próximo día con ese nombre. Decir «el viernes» en viernes es el de dentro de 7."""
    target = WEEKDAYS[found.group("day")]
    ahead = (target - today.weekday()) % 7
    return today + timedelta(days=ahead or 7)


def _day_month(found, today):
    day = int(found.group("number"))
    month = MONTH_NUMBER[found.group("month")]
    for year in (today.year, today.year + 1):
        try:
            when = date(year, month, day)
        except ValueError:
            return None            # 31 de febrero: no se inventa nada
        if when >= today:
            return when
    return None


def _in_days(found, today):
    size = int(found.group("number"))
    if not 1 <= size <= 365:
        return None
    unit = found.group("unit")
    return today + timedelta(days=size * (7 if unit.startswith("seman") else 1))


RULES = (
    (r"\bpasado ?mañana\b", lambda f, today: today + timedelta(days=2)),
    (r"\bmañana\b", lambda f, today: today + timedelta(days=1)),
    (r"\bhoy\b", lambda f, today: today),
    (r"\b(?:el |la )?(?:semana|finde) que viene\b", lambda f, today: today + timedelta(days=7)),
    (r"\b(?:el )?(?P<number>\d{1,2}) de (?P<month>" + "|".join(MONTHS) + r")\b", _day_month),
    (r"\b(?:el |este |este próximo |el próximo )?(?P<day>" +
     "|".join(list(WEEKDAYS)) + r")\b", _weekday),
    (r"\ben (?P<number>\d{1,3}) (?P<unit>d[ií]as?|semanas?)\b", _in_days),
)


FILLER = {"lo", "la", "el", "los", "las", "de", "del", "al", "un", "una", "unos", "unas",
          "que", "ya", "eso", "esto", "esa", "ese", "cosa", "tarea", "pendiente", "y", "a"}


def key_words(said: str) -> list[str]:
    """Las palabras con peso de lo que se dijo, para reconocer de cuál se habla.

    «Ya hice lo del seguro» tiene que encontrar «pagar el seguro»: comparar la frase
    entera no vale, porque nadie repite el pendiente tal cual lo apuntó.
    """
    return [word for word in said.lower().split() if word not in FILLER and len(word) > 1]


def told(stamp: str, today: date | None = None) -> str:
    """Un día que ya pasó, dicho como se dice: «hoy», «ayer», «el lunes 21».

    spoken() es para lo que vence; esto es para lo que ocurrió, y confundirlos daba
    «vencido desde» hablando de una reunión que ya se celebró.
    """
    today = today or date.today()
    try:
        when = date.fromisoformat(str(stamp)[:10])
    except ValueError:
        return ""
    gap = (today - when).days
    if gap == 0:
        return "hoy"
    if gap == 1:
        return "ayer"
    return f"el {DAYS[when.weekday()]} {when.day} de {MONTHS[when.month - 1]}"


def horizon(scope: str, today: date | None = None):
    """Hasta qué día mira cada pregunta. None es «todo», sin fecha incluida.

    «Esta semana» termina el domingo, no dentro de siete días: es lo que significa.
    """
    today = today or date.today()
    if scope == "today":
        return today
    if scope == "week":
        return today + timedelta(days=6 - today.weekday())
    return None


def spoken(when: str, today: date | None = None) -> str:
    """Cómo se dice una fecha en voz alta, en relación al día de hoy.

    Una fecha suelta no dice nada hablando: «el 25» obliga a calcular, y lo que
    importa es si ya venció o si es hoy.
    """
    if not when:
        return "sin fecha"
    today = today or date.today()
    try:
        day = date.fromisoformat(when)
    except ValueError:
        return "sin fecha"
    days = (day - today).days
    named = f"{DAYS[day.weekday()]} {day.day} de {MONTHS[day.month - 1]}"
    if days < 0:
        return f"vencido desde el {named}"
    if days == 0:
        return "hoy"
    if days == 1:
        return "mañana"
    return "el " + named

