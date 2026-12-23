"""Lo que ALPHA hace cuando se lo pides hablando.

El modelo no elige nada de esto: la orden la reconoce `intents`, con reglas fijas,
y aquí solo se ejecuta sobre las mismas piezas que usan los botones. Lo que borra
o cierra no se acepta dictado, por si una palabra llega mal.
"""
from .contracts import Problem
from .ducts import velocity
from .intents import normalize, read

NOTES_ALOUD = 8


def spoken(value: float) -> str:
    """Un número que se pueda leer en voz alta en español."""
    return (f"{value:.2f}" if value % 1 else f"{value:.0f}").replace(".", ",")


class Actions:
    def __init__(self, projects):
        self.projects = projects

    def run(self, pid: int, heard: str):
        """La respuesta a una orden, o None si esto era conversación."""
        intent = read(heard)
        if intent is None:
            return None
        handler = getattr(self, "_" + intent.kind, None)
        if handler is None:
            return None
        try:
            return handler(pid, intent)
        except Problem as exc:
            return {"answer": str(exc), "acted": "ACT_REFUSED"}

    def _duct(self, pid, intent):
        q, w, h = intent.values
        result = velocity([q, w, h])
        return {"answer": f"La velocidad es de {spoken(result['value'])} metros por segundo, "
                          f"con {spoken(q)} metros cúbicos por hora en una sección de "
                          f"{spoken(w)} por {spoken(h)} milímetros.",
                "acted": "ACT_DUCT"}

    def _duct_short(self, pid, intent):
        return {"answer": "Para la velocidad necesito el caudal y las dos medidas. "
                          "Por ejemplo: mil trescientos noventa y cinco por trescientos "
                          "por trescientos.",
                "acted": "ACT_ASKED"}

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
