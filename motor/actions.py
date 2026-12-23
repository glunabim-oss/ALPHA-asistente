"""Lo que ALPHA hace cuando se lo pides hablando.

El modelo no elige nada de esto: la orden la reconoce `intents`, con reglas fijas,
y aquí solo se ejecuta sobre las mismas piezas que usan los botones. Lo que borra
o cierra no se acepta dictado, por si una palabra llega mal.
"""
from .contracts import Problem
from .intents import normalize, read

NOTES_ALOUD = 8
HELP = ("Convierto caudales y presiones. Apunto una nota, te leo las notas y te digo en "
        "qué proyecto estás o te cambio a otro. Borrar y cerrar no los hago dictados.")


def spoken(value: float) -> str:
    """Un número que se pueda leer en voz alta en español."""
    if value == int(value):
        return f"{int(value)}"
    return (f"{value:.2f}" if abs(value) >= 1 else f"{value:.3f}").replace(".", ",")


class Actions:
    def __init__(self, projects):
        self.projects = projects
        self.last = ""

    def run(self, pid: int, heard: str, last: str = ""):
        """La respuesta a una orden, o None si esto era conversación."""
        intent = read(heard)
        if intent is None:
            return None
        handler = getattr(self, "_" + intent.kind, None)
        if handler is None:
            return None
        self.last = last
        try:
            return handler(pid, intent)
        except Problem as exc:
            return {"answer": str(exc), "acted": "ACT_REFUSED"}

    def _convert(self, pid, intent):
        return {"answer": f"Son {spoken(intent.values[0] / intent.factor)} {intent.text}.",
                "acted": "ACT_CONVERT"}

    def _help(self, pid, intent):
        return {"answer": HELP, "acted": "ACT_HELP"}

    def _repeat(self, pid, intent):
        if not self.last:
            return {"answer": "Todavía no te he dicho nada.", "acted": "ACT_ASKED"}
        return {"answer": self.last, "acted": "ACT_REPEAT"}

    def _note(self, pid, intent):
        saved = self.projects.add_note(pid, intent.text)
        return {"answer": "Apuntado: " + intent.text, "acted": "ACT_NOTE",
                "notes": saved["notes"], "revision": saved["revision"]}

    def _note_empty(self, pid, intent):
        return {"answer": "Dime qué apunto.", "acted": "ACT_ASKED"}

    def _notes(self, pid, intent):
        notes = self.projects.open(pid)["project"]["notes"].strip()
        if not notes:
            return {"answer": "Este proyecto todavía no tiene notas.", "acted": "ACT_NOTES"}
        lines = [line.strip() for line in notes.splitlines() if line.strip()]
        shown = lines[-NOTES_ALOUD:]
        older = len(lines) - len(shown)
        head = f"Tienes {len(lines)} notas. " if len(lines) > 1 else "Tienes una nota. "
        tail = f" Y {older} anteriores." if older else ""
        return {"answer": head + " ".join(shown) + tail, "acted": "ACT_NOTES"}

    def _project_which(self, pid, intent):
        space = self.projects.open(pid)
        others = [p["name"] for p in space["projects"] if p["id"] != pid]
        more = (" También tienes " + ", ".join(others) + ".") if others else ""
        return {"answer": "Estás en " + space["project"]["name"] + "." + more,
                "acted": "ACT_PROJECT"}

    def _project_open(self, pid, intent):
        space = self.projects.open(pid)
        wanted = normalize(intent.text)[0].strip()
        matches = [p for p in space["projects"]
                   if normalize(p["name"])[0].strip() == wanted]
        if not matches:
            matches = [p for p in space["projects"]
                       if normalize(p["name"])[0].strip().startswith(wanted)]
        if len(matches) != 1:
            names = ", ".join(p["name"] for p in space["projects"])
            return {"answer": f"No encontré ese proyecto. Tienes {names}.", "acted": "ACT_ASKED"}
        chosen = matches[0]
        if chosen["id"] == pid:
            return {"answer": "Ya estás en " + chosen["name"] + ".", "acted": "ACT_PROJECT"}
        return {"answer": "Abierto " + chosen["name"] + ".", "acted": "ACT_PROJECT",
                "project": chosen["id"]}

    def _guarded(self, pid, intent):
        return {"answer": "Eso no lo hago dictado. Borrar o cerrar ALPHA se hace con los "
                          "botones, para que una palabra mal oída no se lleve nada por delante.",
                "acted": "ACT_REFUSED"}
