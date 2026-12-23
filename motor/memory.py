"""Buscar en lo que ya tienes guardado: notas, actas, pendientes y lo conversado.

La búsqueda es determinista y local. No llama al modelo ni decide nada: encuentra
los pasajes y dice de dónde salen, para que la respuesta se pueda contrastar.
"""
import unicodedata

from .pending import spoken, told

HITS = 5            # cuántos pasajes se devuelven como mucho
TURNS = 600         # cuántos turnos recientes se miran, por proyecto
AROUND = 160        # cuánto texto se devuelve alrededor de lo encontrado
MIN_QUERY = 3


def flatten(text: str) -> str:
    """Sin tildes y en minúsculas: «VEX-03» tiene que encontrarse diciendo «vex 03»."""
    return located(text)[0]


def located(text: str):
    """El texto aplanado y de qué letra del original sale cada letra suya.

    Aplanar cambia la longitud, así que sin el mapa la posición de lo encontrado
    no sirve para recortar el pasaje del texto tal cual se escribió.
    """
    flat, source, space = [], [], False
    for position, letter in enumerate(text.lower()):
        for piece in unicodedata.normalize("NFD", letter):
            if unicodedata.category(piece) == "Mn":
                continue
            if piece.isalnum():
                flat.append(piece)
                source.append(position)
                space = False
            elif not space:
                flat.append(" ")
                source.append(position)
                space = True
    while flat and flat[0] == " ":                 # como hacía strip()
        flat.pop(0)
        source.pop(0)
    while flat and flat[-1] == " ":
        flat.pop()
        source.pop()
    return "".join(flat), source


def excerpt(text: str, position: int) -> str:
    """El pasaje alrededor de lo encontrado, cortado por palabras enteras."""
    start = max(0, position - AROUND // 3)
    piece = text[start:start + AROUND].strip()
    if start:
        piece = piece.partition(" ")[2]
    if start + AROUND < len(text):
        piece = piece.rpartition(" ")[0] + "…"
    return " ".join(piece.split())


def said(rows):
    """Los turnos que son conversación, sin los comandos ni sus respuestas.

    Un comando no es algo que dijeras: «/nota X» ya dejó X en las notas, y la
    respuesta de «/notas» es un volcado de todas, que haría de espejo y aparecería
    en cualquier búsqueda. Los turnos llegan en pares, tú y después ALPHA.
    """
    out, skip = [], False
    for row in rows:
        if row["speaker"] == "Tú":
            skip = row["body"].lstrip().startswith("/")
        if skip:
            continue
        out.append(row)
    return out


class Memory:
    def __init__(self, projects):
        self.projects = projects

    def search(self, words: str, limit: int = HITS) -> list[dict]:
        """Los pasajes que contienen lo buscado, en todos los proyectos."""
        wanted = flatten(words)
        if len(wanted) < MIN_QUERY:
            return []
        found = []
        with self.projects.connection() as con:
            for project in con.execute("SELECT id,name,notes,minutes FROM workspaces ORDER BY id"):
                for field, where in (("notes", "las notas"), ("minutes", "el acta")):
                    found += self._hits(project[field], wanted, project["name"], where, "")
                # Las reuniones guardadas también se buscan: para eso se guardan.
                for row in con.execute("SELECT title,source,minutes,held FROM meetings "
                                       "WHERE project=? ORDER BY id DESC", (project["id"],)):
                    for field in ("minutes", "source"):
                        found += self._hits(row[field], wanted, project["name"],
                                            f"la reunión «{row['title']}»", told(row["held"]))
                for row in con.execute("SELECT text,due FROM pending WHERE project=? AND done=''"
                                       " ORDER BY due='' , due, id", (project["id"],)):
                    # La fecha se dice como se habla: un «2026-12-25» leído en voz alta
                    # no le sirve a nadie.
                    found += self._hits(row["text"], wanted, project["name"], "lo pendiente",
                                        spoken(row["due"]) if row["due"] else "")
                rows = con.execute(
                    "SELECT speaker,body,stamp FROM (SELECT id,speaker,body,stamp FROM turns "
                    "WHERE project=? ORDER BY id DESC LIMIT ?) ORDER BY id",
                    (project["id"], TURNS)).fetchall()
                for row in said(rows):
                    where = "lo que dijiste" if row["speaker"] == "Tú" else "lo que respondió ALPHA"
                    found += self._hits(row["body"], wanted, project["name"], where, row["stamp"])
        return self._once(found)[:limit]

    @staticmethod
    def _once(found):
        """El mismo pasaje una sola vez.

        Una nota apuntada por escrito queda en las notas y también en el historial, así
        que sin esto la misma frase se devuelve dos veces con dos etiquetas distintas.
        Gana el primero, y el recorrido mira las notas antes que lo conversado.
        """
        seen, out = set(), []
        for hit in found:
            mark = (hit["project"], flatten(hit["text"]))
            if mark in seen:
                continue
            seen.add(mark)
            out.append(hit)
        return out

    @staticmethod
    def _hits(text, wanted, project, where, stamp):
        """Una coincidencia por línea como mucho, para no repetir el mismo párrafo."""
        if not text:
            return []
        out = []
        for line in text.splitlines():
            flat, source = located(line)
            position = flat.find(wanted)
            if position < 0:
                continue
            out.append({"project": project, "where": where, "stamp": stamp,
                        "text": excerpt(line, source[position])})
        return out
