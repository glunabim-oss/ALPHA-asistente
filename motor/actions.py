"""Lo que ALPHA hace cuando se lo pides hablando.

El modelo no elige nada de esto: la orden la reconoce `intents`, con reglas fijas,
y aquí solo se ejecuta sobre las mismas piezas que usan los botones. Lo que borra
o cierra no se acepta dictado, por si una palabra llega mal.
"""

from .contracts import Problem
from .control import STEP, lock, press, screenshot
from .intents import help_topic, normalize, read
from .launch import open_thing, resolve
from .memory import Memory
from .outside import spoken_weather, weather, wiki
from .pending import ALOUD, due, key_words, spoken
from .vision import see, shots_folder

NOTES_ALOUD = 8
# Cómo se encabeza cada pregunta, y qué se contesta cuando no hay nada.
HEADING = {"today": "Para hoy tienes {count} cosa{s}.",
           "week": "Esta semana tienes {count} cosa{s}.",
           "all": "En total tienes {count} pendiente{s}."}
EMPTY = {"today": "Para hoy no tienes nada.",
         "week": "Esta semana no tienes nada.",
         "all": "No tienes nada pendiente en ningún proyecto."}
HITS_ALOUD = 3
# Se lee en voz alta. La versión anterior recitaba las catorce capacidades en
# 338 caracteres —unos 23 segundos— y estaba llena: la siguiente no entraba sin
# quitarle palabras a las de antes. Y recitar una lista es justo lo que hace
# que ALPHA suene a máquina.
#
# Ahora dice los grupos y ofrece el detalle. Crece sin alargarse: una capacidad
# nueva entra en su grupo, no en la frase hablada.
HELP = ("Cinco cosas: tus notas, tus pendientes, escribir por ti, mandar en este "
        "PC y mirar fuera. Pregúntame por cualquiera y te la cuento. "
        "Borrar y cerrar no los hago dictados.")

# El detalle de cada grupo, tambien hablado: cada uno corto por su cuenta. Las
# palabras que despiertan cada grupo estan en intents.HELP_GROUPS; aqui solo lo
# que se contesta. Una prueba exige que los nombres coincidan en los dos sitios.
HELP_MORE = {
    "notas":
        "Apunto lo que me dictes en el proyecto abierto, grabo una reunión y te "
        "hago el acta, y busco en todo lo guardado: apuntes, actas y pendientes.",
    "pendientes":
        "Llevo lo que tienes pendiente, con fecha o sin ella. Te digo lo de hoy "
        "o lo de esta semana, y te aviso a su hora.",
    "escribir":
        "Redacto un correo, una carta o una nota interna con lo que sé de tus "
        "proyectos. Tú lo corriges y lo mandas: yo no mando nada.",
    "equipo":
        "Abro programas, carpetas y páginas que ya están aquí. Subo el volumen, "
        "paso o paro la música, bloqueo la sesión y miro tu pantalla.",
    "fuera":
        "Lo único que sale de este PC: el tiempo que hace y una búsqueda en "
        "Wikipedia. Todo lo demás se queda aquí.",
}


def _late(rows) -> list[str]:
    """El aviso de lo vencido, solo si hace falta.

    Con un único pendiente sobra: su propia fecha ya se lee «vencido desde el...».
    """
    late = sum(row["late"] for row in rows)
    if not late or len(rows) == 1:
        return []
    return ["Una ya pasó de fecha." if late == 1 else f"{late} ya pasaron de fecha."]


class Actions:
    def __init__(self, projects):
        self.projects = projects
        self.memory = Memory(projects)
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

    def _help(self, pid, intent):
        # Si nombra un grupo, el detalle de ese grupo. Si no, los grupos.
        group = help_topic(getattr(intent, "text", "") or "")
        return {"answer": HELP_MORE.get(group) or HELP, "acted": "ACT_HELP"}

    def _repeat(self, pid, intent):
        if not self.last:
            return {"answer": "Todavía no te he dicho nada.", "acted": "ACT_ASKED"}
        return {"answer": self.last, "acted": "ACT_REPEAT"}

    def _note(self, pid, intent):
        saved = self.projects.add_note(pid, intent.text)
        return {"answer": "Apuntado: " + intent.text, "acted": "ACT_NOTE",
                "entries": saved["entries"]}

    def _note_empty(self, pid, intent):
        return {"answer": "Dime qué apunto.", "acted": "ACT_ASKED"}

    def _notes(self, pid, intent):
        # Los apuntes se leen del más nuevo al más viejo: hablando, lo último es lo
        # que importa, y lo de hace tres semanas sobra.
        lines = [row["text"] for row in self.projects.open(pid)["entries"]]
        if not lines:
            return {"answer": "Este proyecto todavía no tiene apuntes.", "acted": "ACT_NOTES"}
        shown = lines[:NOTES_ALOUD]
        older = len(lines) - len(shown)
        head = (f"Tienes {len(lines)} apuntes. " if len(lines) > 1
                else "Tienes un apunte. ")
        tail = f" Y {older} anteriores." if older else ""
        return {"answer": head + " ".join(shown) + tail, "acted": "ACT_NOTES"}

    def _project_which(self, pid, intent):
        space = self.projects.open(pid)
        others = [p["name"] for p in space["projects"] if p["id"] != pid]
        more = (" También tienes " + ", ".join(others) + ".") if others else ""
        return {"answer": "Estás en " + space["project"]["name"] + "." + more,
                "acted": "ACT_PROJECT"}

    # Lo que se contesta a cada orden del PC. Se dice lo que se ha hecho, no
    # "hecho": una orden que no se puede comprobar no vale.
    PC_SAID = {"volume_up": "Subo el volumen.", "volume_down": "Bajo el volumen.",
               "volume_mute": "Silencio.", "play_pause": "Listo.",
               "next_track": "Siguiente.", "previous_track": "La anterior.",
               "stop_media": "Parado."}

    def _pc(self, pid, intent):
        """Volumen y multimedia. Es pulsar la tecla que pulsarias tu."""
        veces = STEP if intent.text in ("volume_up", "volume_down") else 1
        press(intent.text, veces)
        return {"answer": self.PC_SAID.get(intent.text, "Hecho."),
                "acted": "ACT_PC", "kept": False}

    def _pc_big(self, pid, intent):
        """Bloquear la sesion. Interrumpe lo que estes haciendo, asi que se
        avisa de lo que va a pasar y se hace: no hay vuelta atras que dar, pero
        tampoco se pierde nada."""
        if intent.text != "lock":
            raise Problem("Eso no se puede hacer.", "PC_DENIED", 400)
        lock()
        return {"answer": "Bloqueo la sesión. Hasta ahora.",
                "acted": "ACT_PC_LOCK", "kept": False}

    def _shot(self, pid, intent):
        """Una captura. Donde quedó se dice: una captura perdida no sirve."""
        out = screenshot(shots_folder(self.projects, pid))
        return {"answer": "Captura guardada en " + out["shot"],
                "acted": "ACT_SHOT", "kept": False}

    def _outside_off(self, what):
        """ALPHA no sale a internet mientras no se lo enciendas."""
        raise Problem(
            "Para " + what + " tengo que salir a internet, y está apagado. "
            "Puedes encenderlo en Equipo.", "OUTSIDE_OFF", 409)

    def _weather(self, pid, intent):
        """El tiempo. Lo único que sale de tu PC es el nombre del sitio."""
        setting = self.projects.outside()
        if not setting["allowed"]:
            self._outside_off("mirar el tiempo")
        place = intent.text.strip() or setting["place"]
        if not place:
            raise Problem("Dime de qué sitio, o guarda el tuyo en Equipo.",
                          "PLACE_MISSING", 400)
        return {"answer": spoken_weather(weather(place)),
                "acted": "ACT_WEATHER", "kept": False}

    def _wiki(self, pid, intent):
        """Wikipedia en español. Sale el término, y nada más."""
        if not self.projects.outside()["allowed"]:
            self._outside_off("buscar fuera")
        out = wiki(intent.text)
        return {"answer": out["title"] + ". " + out["text"] + "\n\n" + out["link"],
                "acted": "ACT_WIKI", "kept": False}

    def _see(self, pid, intent):
        """Lo que hay en la pantalla: la captura y la mirada, encadenadas.

        Nada sale del PC. La imagen va a Ollama, en 127.0.0.1, igual que todo
        lo demás que ALPHA le pregunta.
        """
        out = see(screenshot(shots_folder(self.projects, pid))["shot"], intent.text or "")
        return {"answer": out["seen"], "acted": "ACT_SEE", "kept": False,
                "shot": out["shot"]}

    def _open(self, pid, intent):
        """Abrir algo del PC. Lo que se abre sale de lo que hay instalado y de
        las carpetas de los proyectos: la frase elige, no crea."""
        thing = resolve(intent.text, self.projects, intent.scope or "any")
        open_thing(thing)
        said = {"programa": "Abriendo", "carpeta": "Abriendo la carpeta",
                "web": "Abriendo"}[thing.kind]
        return {"answer": f"{said} {thing.name}.", "acted": "ACT_OPEN", "kept": False}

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

    def _search(self, pid, intent):
        """Lo que haya guardado sobre eso, con el proyecto y el sitio de donde sale."""
        asked = intent.text.strip()
        hits = self.memory.search(asked)
        if not hits:
            return {"answer": f"No encontré nada sobre {asked}.", "acted": "ACT_SEARCH"}
        said = [f"Encontré {len(hits)}." if len(hits) > 1 else "Encontré una."]
        for hit in hits[:HITS_ALOUD]:
            # «El 23/12 03:08» se lee bien; «el el viernes 25», no: los pendientes ya
            # traen su fecha dicha como se habla.
            stamp = hit["stamp"]
            when = (f" el {stamp}" if stamp[:1].isdigit() else f" {stamp}") if stamp else ""
            said.append(f"En {hit['project']}, en {hit['where']}{when}: {hit['text']}")
        if len(hits) > HITS_ALOUD:
            said.append(f"Hay {len(hits) - HITS_ALOUD} más.")
        return {"answer": " ".join(said), "acted": "ACT_SEARCH", "hits": hits}

    def _remind(self, pid, intent):
        """Apunta algo por hacer. Si no se dijo fecha, se dice que no la tiene."""
        when, what = due(intent.text)
        if not what:
            return self._remind_empty(pid, intent)
        out = self.projects.add_pending(pid, what, when.isoformat() if when else "")
        return {"answer": f"Apuntado, {spoken(when.isoformat() if when else '')}: {what}.",
                "acted": "ACT_REMIND", "pending": out["pending"]}

    def _remind_empty(self, pid, intent):
        return {"answer": "Dime qué te recuerdo, y cuándo si tiene fecha.",
                "acted": "ACT_ASKED"}

    def _pending(self, pid, intent):
        rows = self.projects.pending(pid)["pending"]
        if not rows:
            return {"answer": "No tienes nada pendiente aquí.", "acted": "ACT_PENDING"}
        said = [f"Tienes {len(rows)} pendientes." if len(rows) > 1 else "Tienes uno."]
        said += _late(rows)
        for row in rows[:ALOUD]:
            said.append(f"{row['text']}, {row['when']}.")
        if len(rows) > ALOUD:
            said.append(f"Y {len(rows) - ALOUD} más.")
        return {"answer": " ".join(said), "acted": "ACT_PENDING", "pending": rows}

    def _agenda(self, pid, intent):
        """Lo pendiente de todos los proyectos, diciendo de cuál es cada cosa."""
        rows = self.projects.agenda(intent.text)["agenda"]
        if not rows:
            return {"answer": EMPTY[intent.text], "acted": "ACT_AGENDA"}
        said = [HEADING[intent.text].format(count=len(rows),
                                            s="" if len(rows) == 1 else "s")]
        said += _late(rows)
        for row in rows[:ALOUD]:
            said.append(f"En {row['project']}, {row['text']}, {row['when']}.")
        if len(rows) > ALOUD:
            said.append(f"Y {len(rows) - ALOUD} más.")
        return {"answer": " ".join(said), "acted": "ACT_AGENDA", "agenda": rows}

    def _pending_which(self, pid, intent):
        """Dijo que algo está hecho, pero no cuál. Preguntar es lo único seguro.

        Dar por hecho el que no era deja la tarea de verdad sin volver a aparecer.
        """
        rows = self.projects.pending(pid)["pending"]
        if not rows:
            return {"answer": "No tienes nada pendiente aquí.", "acted": "ACT_PENDING"}
        if len(rows) == 1:
            said = f"¿Te refieres a {rows[0]['text']}?"
        else:
            names = ", ".join(row["text"] for row in rows[:ALOUD])
            said = f"¿Cuál de los {len(rows)}? Tienes: {names}."
        return {"answer": said, "acted": "ACT_ASKED", "pending": rows}

    def _pending_done(self, pid, intent):
        """Lo da por hecho solo si no hay duda de cuál es."""
        rows = self.projects.pending(pid)["pending"]
        wanted = key_words(normalize(intent.text)[0])
        matches = [row for row in rows
                   if wanted and all(word in normalize(row["text"])[0] for word in wanted)]
        if len(matches) != 1:
            return self._pending_which(pid, intent)
        out = self.projects.finish_pending(pid, matches[0]["id"])
        return {"answer": f"Hecho: {out['finished']}.", "acted": "ACT_DONE",
                "pending": out["pending"]}

    def _guarded(self, pid, intent):
        return {"answer": "Eso no lo hago dictado. Borrar o cerrar ALPHA se hace con los "
                          "botones, para que una palabra mal oída no se lleve nada por delante.",
                "acted": "ACT_REFUSED"}
