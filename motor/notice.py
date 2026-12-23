"""Lo que ALPHA nota sin que se lo pidas.

Hasta ahora ALPHA hablaba primero solo para dos cosas: saludarte con la agenda y
avisar de un recordatorio. Las dos son cosas que TU habias puesto. Esto es lo
otro: mirar lo guardado y darse cuenta.

Las tres reglas que mandan aqui, y son casi todo el valor:

1. UNA cosa por apertura, como mucho. Un asistente que suelta una lista al abrir
   se convierte en algo que cierras sin leer.
2. Nunca la misma dos veces seguidas. Repetir es la forma mas rapida de que
   dejes de hacerle caso.
3. Solo lo que puedes resolver. "Llevas tres dias sin abrir Torre Norte" no es
   una observacion, es un reproche.
"""

from datetime import date, timedelta

# Una reunion se da por reciente el mismo dia: no se avisa de que falta el acta
# de algo que acabas de grabar hace diez minutos.
MEETING_WAIT = 1
# Un apunte sin fecha no molesta a nadie hasta que lleva semanas ahi.
STALE_DAYS = 14
STALE_LEAST = 3
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def _day(when: str):
    try:
        return date.fromisoformat(str(when)[:10])
    except ValueError:
        return None


def _said(day: date):
    return "%d de %s" % (day.day, MONTHS[day.month - 1])


def undrafted(projects, today: date):
    """Una reunion que grabaste y nunca pase a limpio."""
    with projects.connection() as con:
        rows = con.execute(
            "SELECT m.title, m.held, w.name AS project FROM meetings m "
            "JOIN workspaces w ON w.id = m.project "
            "WHERE m.source <> '' AND m.minutes = '' ORDER BY m.held").fetchall()
    for row in rows:
        held = _day(row["held"])
        if held and (today - held).days >= MEETING_WAIT:
            return ("La reunión «%s» del %s sigue sin acta. La grabaste y no la "
                    "pasé a limpio." % (row["title"], _said(held)))
    return ""


def stale(projects, today: date):
    """Apuntes sin fecha que llevan semanas ahi.

    No se dice cuales: la gracia es que decidas, no que te los lea.
    """
    edge = (today - timedelta(days=STALE_DAYS)).isoformat()
    with projects.connection() as con:
        count = con.execute(
            "SELECT count(*) AS n FROM pending "
            "WHERE done = '' AND due = '' AND created <> '' AND created < ?",
            (edge,)).fetchone()["n"]
    if count < STALE_LEAST:
        return ""
    return ("Tienes %d cosas apuntadas sin fecha desde hace más de dos semanas. "
            "O les pones día, o las quito." % count)


# El orden importa: lo primero que encaje es lo unico que se dice.
RULES = (("acta", undrafted), ("viejos", stale))


def noticed(projects, today=None):
    """Lo unico que ALPHA dice al abrir, o nada.

    Devuelve {"say": texto, "about": que regla fue}. Vacio quiere decir que no
    hay nada que merezca interrumpirte, que es el caso corriente.
    """
    today = today or date.today()
    last = projects.setting("noticed")
    for about, rule in RULES:
        line = rule(projects, today)
        if not line:
            continue
        if about == last:
            continue                 # Ya se dijo la vez pasada: no se repite.
        projects.save_setting("noticed", about)
        return {"say": line, "about": about}
    # Nada que decir: se olvida lo ultimo, para que pueda volver a decirse si
    # vuelve a pasar. Si no, callaria para siempre sobre eso.
    if last:
        projects.save_setting("noticed", "")
    return {"say": "", "about": ""}
