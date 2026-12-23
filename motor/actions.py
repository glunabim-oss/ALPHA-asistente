"""Lo que ALPHA hace cuando se lo pides hablando.

El modelo no elige nada de esto: la orden la reconoce `intents`, con reglas fijas,
y aquí solo se ejecuta sobre las mismas piezas que usan los botones. Lo que borra
o cierra no se acepta dictado, por si una palabra llega mal.
"""
from .contracts import Problem
from .ducts import area_of, equivalent, flow_in, round_area, section_for, speed_in
from .intents import Intent, normalize, read

NOTES_ALOUD = 8
HELP = ("Puedo calcular ductos: la velocidad, el caudal, la sección que necesitas y el "
        "diámetro equivalente. Convierto caudales y presiones. Apunto una nota, te leo "
        "las notas y te digo en qué proyecto estás o te cambio a otro. Borrar y cerrar "
        "no los hago dictados.")


def spoken(value: float) -> str:
    """Un número que se pueda leer en voz alta en español."""
    if value == int(value):
        return f"{int(value)}"
    return (f"{value:.2f}" if abs(value) >= 1 else f"{value:.3f}").replace(".", ",")


def size(width: float, height: float) -> str:
    return f"{spoken(width)} por {spoken(height)} milímetros"


class Actions:
    def __init__(self, projects):
        self.projects = projects
        self.last = ""
        self.duct = None

    def run(self, pid: int, heard: str, last: str = "", duct=None):
        """La respuesta a una orden, o None si esto era conversación."""
        intent = read(heard)
        if intent is None:
            return None
        handler = getattr(self, "_" + intent.kind, None)
        if handler is None:
            return None
        self.last, self.duct = last, duct
        try:
            done = handler(pid, intent)
        except Problem as exc:
            return {"answer": str(exc), "acted": "ACT_REFUSED"}
        # El ducto del que se habla se recuerda mientras dure la conversación.
        return {**done, "duct": self.duct} if self.duct else done

    def _duct(self, pid, intent):
        q, w, h = intent.values
        speed = speed_in(q, area_of(w, h))
        self.duct = (w, h)
        return {"answer": f"La velocidad es de {spoken(speed)} metros por segundo, con "
                          f"{spoken(q)} metros cúbicos por hora en una sección de "
                          f"{size(w, h)}.",
                "acted": "ACT_DUCT"}

    def _duct_round(self, pid, intent):
        q, diameter = intent.values
        speed = speed_in(q, round_area(diameter))
        self.duct = (diameter,)
        return {"answer": f"La velocidad es de {spoken(speed)} metros por segundo, con "
                          f"{spoken(q)} metros cúbicos por hora en un redondo de "
                          f"{spoken(diameter)} milímetros.",
                "acted": "ACT_DUCT"}

    def _flow_rect(self, pid, intent):
        speed, w, h = intent.values
        self.duct = (w, h)
        return {"answer": f"A {spoken(speed)} metros por segundo por {size(w, h)} pasan "
                          f"{spoken(round(flow_in(speed, area_of(w, h))))} metros cúbicos "
                          f"por hora.",
                "acted": "ACT_DUCT"}

    def _flow_round(self, pid, intent):
        speed, diameter = intent.values
        flow = flow_in(speed, round_area(diameter))
        self.duct = (diameter,)
        return {"answer": f"A {spoken(speed)} metros por segundo por un redondo de "
                          f"{spoken(diameter)} milímetros pasan {spoken(round(flow))} "
                          f"metros cúbicos por hora.",
                "acted": "ACT_DUCT"}

    def _section(self, pid, intent):
        flow, speed = intent.values
        need = section_for(flow, speed)
        return {"answer": f"Para {spoken(flow)} metros cúbicos por hora a {spoken(speed)} "
                          f"metros por segundo necesitas un cuadrado de "
                          f"{spoken(round(need['side']))} milímetros de lado, o un redondo "
                          f"de {spoken(round(need['diameter']))} milímetros.",
                "acted": "ACT_DUCT"}

    def _equivalent(self, pid, intent):
        w, h = intent.values
        self.duct = (w, h)
        return {"answer": f"El diámetro equivalente de {size(w, h)} es "
                          f"{spoken(round(equivalent(w, h)))} milímetros.",
                "acted": "ACT_DUCT"}

    def _convert(self, pid, intent):
        return {"answer": f"Son {spoken(intent.values[0] / intent.factor)} {intent.text}.",
                "acted": "ACT_CONVERT"}

    def _help(self, pid, intent):
        return {"answer": HELP, "acted": "ACT_HELP"}

    def _repeat(self, pid, intent):
        if not self.last:
            return {"answer": "Todavía no te he dicho nada.", "acted": "ACT_ASKED"}
        return {"answer": self.last, "acted": "ACT_REPEAT"}

    def _duct_short(self, pid, intent):
        """«Y a 1500 qué velocidad lleva» se entiende si ya hablábamos de un ducto."""
        if intent.values and self.duct:
            return self._again("_duct", "_duct_round", intent.values[0])
        return {"answer": "Para la velocidad necesito el caudal y las medidas. Por ejemplo: "
                          "velocidad de mil trescientos noventa y cinco por trescientos por "
                          "trescientos.",
                "acted": "ACT_ASKED"}

    def _flow_short(self, pid, intent):
        if intent.values and self.duct:
            return self._again("_flow_rect", "_flow_round", intent.values[0])
        return {"answer": "Para el caudal necesito la velocidad y las medidas. Por ejemplo: "
                          "qué caudal pasa a cuatro metros por segundo por trescientos por "
                          "trescientos.",
                "acted": "ACT_ASKED"}

    def _again(self, rect, circle, value):
        """La misma cuenta sobre el ducto del que ya se hablaba, diciéndolo en la respuesta."""
        handler = getattr(self, rect if len(self.duct) == 2 else circle)
        return handler(0, Intent("", (value, *self.duct)))

    def _equivalent_short(self, pid, intent):
        return {"answer": "Dime las dos medidas del ducto y te doy su diámetro equivalente.",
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
