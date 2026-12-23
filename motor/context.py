"""Lo que ALPHA sabe sin que se lo preguntes: en qué día vive y con quién habla.

Un modelo sin fecha se la inventa, y sin saber quién pregunta responde a cualquiera.
Los nombres de día y mes van escritos aquí a propósito: el idioma del sistema no se
puede dar por hecho, y menos en Windows.
"""
from datetime import datetime

DAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre")
NAME_LIMIT = 40
ABOUT_LIMIT = 200


def today(now: datetime | None = None) -> str:
    """La fecha como se dice en voz alta, con la hora del reloj de este PC."""
    now = now or datetime.now()
    return (f"{DAYS[now.weekday()]} {now.day} de {MONTHS[now.month - 1]} "
            f"de {now.year}, {now:%H:%M}")


def facts(owner: dict, project: str = "", now: datetime | None = None) -> str:
    """El bloque que se añade a las instrucciones, en una sola pieza."""
    lines = ["", "Hoy es " + today(now) + ", hora de este PC."]
    name = (owner or {}).get("name", "").strip()
    about = (owner or {}).get("about", "").strip()
    if name:
        lines.append(f"Hablas con {name}.")
    if about:
        lines.append(f"Lo que {name or 'esta persona'} te ha contado de sí: {about}")
    if project:
        lines.append(f"El proyecto abierto es {project}.")
    lines.append("No sabes nada más de esta persona. No supongas su cargo, su empresa ni "
                 "dónde está, y no inventes fechas: si necesitas un dato así, pídelo.")
    return "\n".join(lines)
