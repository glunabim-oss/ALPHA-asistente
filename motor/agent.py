"""El bucle: el modelo planifica y encadena, el permiso decide que se ejecuta.

Hasta ahora una frase se comparaba contra una lista cerrada y disparaba UNA
accion. El modelo solo redactaba. Eso bastaba mientras las herramientas solo
escribian en la libreta de ALPHA; dejo de bastar el dia que una abrio algo
del PC.

Aqui el modelo si elige que herramienta llamar, y encadena: ve el resultado
de cada una antes de pedir la siguiente. Lo que NO decide es si se ejecuta.
Eso lo dice el nivel de cada herramienta, que esta escrito aqui y no en el
modelo:

    mirar     solo lee lo que ya tienes. Va sola.
    abrir     abre algo que ya esta en el PC. Va sola.
    escribir  escribe en la libreta, y se puede deshacer. Va sola.
    pedir     no se puede deshacer. Se para y te pregunta.

Un modelo de 8B se equivoca. Por eso el catalogo es cerrado, los argumentos
se comprueban uno a uno, y nada de lo que el modelo diga puede subir el nivel
de una herramienta ni inventarse una que no este aqui.
"""

from dataclasses import dataclass
from typing import Callable

from .contracts import Problem
from .control import STEP, press, screenshot
from .outside import spoken_weather, weather, wiki
from .vision import see, shots_folder

STEPS = 6          # Cuantas herramientas como mucho en una peticion.
ALONE = ("mirar", "abrir", "escribir")   # Los niveles que no preguntan.


@dataclass(frozen=True)
class Skill:
    """Una herramienta que el modelo puede pedir."""
    tier: str
    says: str                       # Que hace, dicho para el modelo.
    takes: dict                     # Que argumentos lleva.
    needs: tuple
    run: Callable                   # (mesa, pid, args) -> lo que vio
    tells: Callable = None          # Como se cuenta al usuario, si hay que contarlo


# Las dos herramientas que salen del PC. Con el interruptor apagado no se le
# ofrecen al modelo siquiera: no puede pedir lo que no esta en su catalogo.
OUTSIDE_SKILLS = ("tiempo", "wikipedia")

# Lo que el modelo puede mandar al equipo. Es una lista cerrada, en palabras que
# el modelo entienda, y cada una apunta a una tecla de verdad.
#
# Bloquear la sesion NO esta aqui, a proposito: eso interrumpe lo que estes
# haciendo, y lo decide una frase tuya, no un modelo.
ORDERS = {"volumen_arriba": "volume_up", "volumen_abajo": "volume_down",
          "silenciar": "volume_mute", "pausar_o_seguir": "play_pause",
          "siguiente": "next_track", "anterior": "previous_track",
          "parar": "stop_media"}
ORDERS_SAID = {"volumen_arriba": "Subo el volumen.", "volumen_abajo": "Bajo el volumen.",
               "silenciar": "Silencio.", "pausar_o_seguir": "Listo.",
               "siguiente": "Siguiente.", "anterior": "La anterior.",
               "parar": "Parado."}


def catalogue(projects, memory, launch, write=None, close=None):
    """Lo que ALPHA sabe hacer, con su nivel. Cerrado a proposito."""
    word = {"type": "string"}
    return {
        "buscar": Skill(
            "mirar", "Busca en lo que el usuario tiene guardado: apuntes, actas, "
            "reuniones, documentos y lo conversado, de todos sus proyectos.",
            {"que": word}, ("que",),
            lambda m, pid, a: {"encontrado": memory.search(a["que"])}),
        "agenda": Skill(
            "mirar", "Lo que el usuario tiene pendiente con fecha. ambito: hoy, "
            "semana o todo.",
            {"ambito": {"type": "string", "enum": ["hoy", "semana", "todo"]}}, (),
            lambda m, pid, a: projects.agenda(
                {"hoy": "today", "semana": "week"}.get(a.get("ambito"), "all"))),
        "pendientes": Skill(
            "mirar", "Lo que queda por hacer en el proyecto abierto, con o sin fecha.",
            {}, (), lambda m, pid, a: projects.pending(pid)),
        "redactar": Skill(
            # Redactar no manda nada: deja un borrador en pantalla para que lo
            # leas. Por eso es de mirar y no de pedir permiso. Lo que no se
            # puede deshacer es mandarlo, y eso lo haces tu, fuera de ALPHA.
            "mirar", "Redacta un correo, una carta o una nota interna con lo que "
            "hay guardado. Lo deja escrito en la pantalla Redactar; NO lo manda. "
            "clase: correo, carta o nota.",
            {"clase": {"type": "string", "enum": ["correo", "carta", "nota"]},
             "sobre": {"type": "string",
                       "description": "Que hay que decir, en una frase."},
             "para": {"type": "string", "description": "A quien va dirigido."}},
            ("sobre",),
            lambda m, pid, a: write(
                {"id": pid, "model": m, "kind": a.get("clase") or "correo",
                 "about": a["sobre"], "to": a.get("para", "")})
            if write else {"escrito": "No puedo redactar ahora mismo."}),
        "cerrar_reunion": Skill(
            # Escribe el acta, apunta los pendientes y deja el correo escrito.
            # Todo eso se deshace, asi que es de escribir y no de pedir permiso.
            # Lo que no se deshace es mandar el correo, y eso no lo hace.
            "escribir", "Cierra la reunion abierta: escribe el acta, apunta los "
            "pendientes que diga y deja un correo de seguimiento escrito en "
            "Redactar. NO manda el correo. Usalo cuando el usuario diga que la "
            "reunion ha terminado.",
            {}, (),
            lambda m, pid, a: close({"id": pid, "model": m})
            if close else {"hecho": "No puedo cerrar reuniones ahora mismo."},
            lambda a, saw: _closed(saw)),
        "proyectos": Skill(
            "mirar", "Los proyectos del usuario y cual tiene abierto.",
            {}, (), lambda m, pid, a: {"proyectos": projects.open(pid)["projects"]}),
        "tiempo": Skill(
            "mirar", "El tiempo en un sitio. Sale a internet: lo unico que sale "
                     "de este PC es el nombre del sitio.",
            {"sitio": {"type": "string",
                       "description": "Ciudad o pueblo. Vacio para el sitio guardado."}},
            (),
            lambda m, pid, a: weather((a.get("sitio") or "").strip()
                                      or projects.outside()["place"]),
            lambda a, saw: spoken_weather(saw)),
        "wikipedia": Skill(
            "mirar", "Buscar un termino en Wikipedia en espanol. Sale a internet: "
                     "lo unico que sale de este PC es el termino.",
            {"termino": {"type": "string"}}, ("termino",),
            lambda m, pid, a: wiki(a["termino"])),
        "mandar": Skill(
            "abrir", "Mandar en el equipo: volumen y multimedia. Es pulsar la "
                     "tecla que pulsaria el usuario.",
            {"que": {"type": "string", "enum": list(ORDERS)}}, ("que",),
            lambda m, pid, a: press(ORDERS[a["que"]],
                                    STEP if a["que"].startswith("volumen_") else 1),
            lambda a, saw: ORDERS_SAID[a["que"]]),
        "ver_pantalla": Skill(
            "mirar", "Mirar la pantalla del usuario y decir que hay. La captura "
                     "no sale de este PC.",
            {"pregunta": {"type": "string",
                          "description": "Que mirar. Vacio para describirla."}},
            (),
            lambda m, pid, a: see(screenshot(shots_folder(projects, pid))["shot"],
                                  a.get("pregunta", "")),
            lambda a, saw: saw["seen"]),
        "abrir": Skill(
            "abrir", "Abre algo que YA esta en este PC: un programa instalado, la "
            "carpeta de un proyecto, o una pagina web. No ejecuta ordenes.",
            {"que": word}, ("que",),
            lambda m, pid, a: _open(launch, projects, a["que"]),
            lambda a, saw: "Abriendo " + saw["abierto"] + "."),
        "apuntar": Skill(
            "escribir", "Guarda un apunte en el proyecto abierto.",
            {"texto": word}, ("texto",),
            lambda m, pid, a: {"apuntado": projects.add_note(pid, a["texto"])["entries"][0]["text"]},
            lambda a, saw: "Apuntado: " + saw["apuntado"]),
        "recordar": Skill(
            "escribir", "Apunta algo pendiente. fecha en formato AAAA-MM-DD, o "
            "vacia si el usuario no dijo cuando. No inventes una fecha.",
            {"texto": word, "fecha": word}, ("texto",),
            lambda m, pid, a: {"pendiente": projects.add_pending(
                pid, a["texto"], a.get("fecha", ""))["pending"][0]["text"]},
            lambda a, saw: "Te lo recuerdo: " + saw["pendiente"]),
        # De aqui para abajo no se puede deshacer, asi que no se ejecuta solo.
        "quitar_pendiente": Skill(
            "pedir", "Quita un pendiente de la lista. No es lo mismo que darlo "
            "por hecho: quitarlo lo borra, no lo archiva.",
            {"cual": {"type": "integer"}}, ("cual",),
            lambda m, pid, a: projects.drop_pending(pid, int(a["cual"])),
            lambda a, saw: "Quitado de la lista. No queda archivado: esto no es "
                           "darlo por hecho."),
        "borrar_proyecto": Skill(
            "pedir", "Borra un proyecto entero con sus apuntes, reuniones, "
            "pendientes y lo conversado.",
            {"cual": {"type": "integer"}}, ("cual",),
            lambda m, pid, a: projects.remove(int(a["cual"])),
            lambda a, saw: "Proyecto borrado con todo lo suyo."),
    }


def _open(launch, projects, said):
    thing = launch["resolve"](said, projects, "any")
    launch["open"](thing)
    return {"abierto": thing.name, "clase": thing.kind}


def declare(skills):
    """El catalogo en la forma que entiende Ollama."""
    return [{"type": "function", "function": {
        "name": name, "description": skill.says,
        "parameters": {"type": "object", "properties": skill.takes,
                       "required": list(skill.needs)}}}
            for name, skill in skills.items()]


def check(skill, args):
    """Que los argumentos sean los que son. Un hueco a ojo es peor que un fallo."""
    for needed in skill.needs:
        if not str(args.get(needed, "")).strip():
            raise Problem(f"Falta {needed}.", "AGENT_ARGS", 400)
    clean = {}
    for name, value in args.items():
        if name not in skill.takes:
            continue                      # Lo que no esta en el catalogo, no pasa.
        if not isinstance(value, (str, int, float)):
            raise Problem(f"{name} no es un dato simple.", "AGENT_ARGS", 400)
        value = str(value).strip()[:400].replace("\n", " ")
        # Si el catalogo dice de cuales elegir, se comprueba. Declararselo al
        # modelo y no comprobarlo era un 500 esperando: un 8B manda cosas que
        # no estan en la lista, y la herramienta reventaba buscandolas.
        choices = skill.takes[name].get("enum")
        if choices is not None and value not in choices:
            raise Problem(
                f"{name} tiene que ser uno de: " + ", ".join(choices),
                "AGENT_ARGS", 400)
        clean[name] = value
    return clean


# La disciplina con las herramientas es la misma se escriba o se hable, asi que
# vive suelta: el bucle la usa con el caracter escrito y la voz con el hablado.
# Tener dos copias seria tener dos reglas.
TOOL_RULES = """
Tienes herramientas. Usalas para averiguar antes de contestar, y encadena las
que hagan falta: mira el resultado de una antes de pedir la siguiente.

Reglas que no se saltan:
- No inventes datos del usuario. Si no lo sabes, usa una herramienta o dilo.
- No inventes fechas. Si no dijo cuando, deja la fecha vacia.
- Cuando ya sepas lo que hace falta, contesta sin pedir mas herramientas.
- Si una herramienta falla, dilo tal cual; no lo rellenes con lo que supones.
"""

RULES = ("""Eres ALPHA, el asistente de {owner}. Hablas en español, en corto.
""" + TOOL_RULES + """
Como hablas:
- Al grano. Nada de "claro", "por supuesto" ni "con mucho gusto".
- No repitas la pregunta antes de contestar.
- Su nombre, casi nunca. Una vez al saludar, no en cada frase.
- "No lo se" se dice asi, sin rodeos ni disculpas.
{facts}""")


# Como se dice cada herramienta en voz alta. Los nombres del catalogo son para
# el protocolo -ver_pantalla, quitar_pendiente- y leidos en una frase suenan a
# jerga; el modelo los repetia tal cual cuando se le preguntaba que sabe hacer.
#
# Van aparte y no como un campo mas de Skill porque las catorce se construyen
# por posicion: un campo nuevo en medio les cambiaria el sentido a todas a la
# vez, que es el fallo que ya me comi con Engines. Una prueba exige que haya
# exactamente una frase por herramienta, ni de mas ni de menos, asi que esto no
# puede quedarse viejo en silencio.
PLAIN = {
    "abrir": "abrir programas y carpetas de este PC",
    "agenda": "decirte que tienes para hoy o esta semana",
    "apuntar": "tomar apuntes en el proyecto abierto",
    "borrar_proyecto": "borrar un proyecto entero (te pregunta antes)",
    "buscar": "buscar en todo lo que tienes guardado",
    "cerrar_reunion": "cerrar la reunion dejando el acta con sus pendientes y el correo escrito",
    "mandar": "subir el volumen y manejar la musica",
    "pendientes": "decirte lo que queda por hacer",
    "proyectos": "decirte que proyectos tienes",
    "quitar_pendiente": "quitar un pendiente (te pregunta antes)",
    "recordar": "apuntar algo pendiente con su fecha",
    "redactar": "escribir un correo o una carta",
    "tiempo": "mirar el tiempo que hace",
    "ver_pantalla": "mirar tu pantalla y decirte que hay",
    "wikipedia": "buscar algo en Wikipedia",
}


def _closed(saw) -> str:
    """Lo que ALPHA dice al cerrar una reunion. Corto, que se oye en voz alta."""
    if "hecho" in saw:
        return str(saw["hecho"])
    tasks = saw.get("pending") or []
    said = "Acta " + ("tuya, sin tocar" if saw.get("written_by_you") else "escrita")
    said += ". " + (f"{len(tasks)} pendiente" + ("" if len(tasks) == 1 else "s")
                    + " apuntado" + ("" if len(tasks) == 1 else "s")
                    if tasks else "Sin pendientes")
    said += ". " + ("El correo no ha salido" if saw.get("trouble")
                    else "Correo de seguimiento en Redactar, sin mandar") + "."
    return said


def can_do(skills) -> str:
    """Lo que ALPHA sabe hacer, en una linea, sacado del catalogo de verdad.

    El modelo tenia las herramientas en la lista de llamadas pero nada que
    leer sobre si mismo, asi que a «¿puedes ver mi pantalla?» contestaba que
    no: respondia desde su entrenamiento, no desde lo que ALPHA es. Y a un
    «hola» soltaba un saludo de asistente generico. Sacarlo del catalogo y no
    escribirlo a mano es lo que impide que la lista mienta cuando cambien las
    herramientas.
    """
    # En palabras, no con los nombres del protocolo. Una herramienta sin frase
    # sale por su nombre antes que desaparecer de la lista: que suene raro es
    # mejor que que ALPHA crea que no sabe hacerlo.
    dicho = sorted(PLAIN.get(name, name) for name in skills)
    return ("Puedes, de verdad y ahora mismo: " + "; ".join(dicho) + ". "
            "Si te preguntan si puedes algo de eso, la respuesta es que si, "
            "y lo haces en vez de describirlo.")


def think(ask, model, skills, projects, memory, pid, heard, facts="", owner="usuario",
          steps=STEPS, watch=None, style=None, history=()):
    """Una peticion entera: el modelo planifica, encadena y contesta.

    `ask` es run_tools. `watch(name, tier, outcome)` recibe cada paso para la
    bitacora: se le pasa que herramienta y como acabo, nunca lo que decia.

    Devuelve {"answer", "did": [...], "asks": [...], "steps"}. `asks` son las
    herramientas de nivel "pedir" que el modelo quiso usar y NO se ejecutaron.
    """
    tools = declare(skills)
    talk = [{"role": "system",
             "content": (style or RULES).format(owner=owner, facts=facts)
                        + "\n" + can_do(skills)}]
    # Lo hablado va como turnos de chat, no como una transcripcion metida en un
    # solo mensaje. Pasarsela entera, acabada en "ALPHA:", es un prompt de
    # autocompletar dentro de una API de chat: el modelo CONTINUA la
    # transcripcion en vez de contestar, y lo que sale es un eco de la frase.
    for who, what in history:
        talk.append({"role": "user" if who == "Tú" else "assistant",
                     "content": what})
    talk.append({"role": "user", "content": heard})
    did, asks, failed = [], [], []
    for step in range(steps):
        text, wanted, _ = ask(model, talk, tools)
        if not wanted:
            return {"answer": text, "did": did, "asks": asks,
                    "steps": step + 1, "failed": failed}
        talk.append({"role": "assistant", "content": text,
                     "tool_calls": [{"function": {"name": n, "arguments": a}}
                                    for n, a in wanted]})
        for name, args in wanted:
            skill = skills.get(name)
            if skill is None:
                # El modelo se invento una herramienta. Se le dice, no se adivina.
                talk.append({"role": "tool", "name": name,
                             "content": "No existe esa herramienta."})
                _note(watch, name, "?", "NO_EXISTE")
                continue
            if skill.tier not in ALONE:
                asks.append({"tool": name, "args": args, "says": skill.says})
                talk.append({"role": "tool", "name": name,
                             "content": "Pendiente de que el usuario lo confirme."})
                _note(watch, name, skill.tier, "PREGUNTA")
                continue
            try:
                saw = skill.run(None, pid, check(skill, args))
            except Problem as exc:
                # El fallo se le cuenta al modelo Y se guarda para el usuario.
                # Solo contarselo al modelo deja que conteste "hecho" cuando no
                # se hizo: con un 8B eso pasa, y es peor que el propio fallo.
                talk.append({"role": "tool", "name": name, "content": str(exc)})
                failed.append(str(exc))
                _note(watch, name, skill.tier, exc.code)
                continue
            did.append({"tool": name, "tier": skill.tier,
                        "said": skill.tells(args, saw) if skill.tells else ""})
            talk.append({"role": "tool", "name": name, "content": _brief(saw)})
            _note(watch, name, skill.tier, "OK")
    # Se acabaron los pasos: se contesta con lo que haya, no se sigue en bucle.
    return {"answer": text or "Me he enredado. Preguntamelo de otra forma.",
            "did": did, "asks": asks, "steps": steps, "failed": failed}


def _note(watch, name, tier, outcome):
    if watch:
        watch(name, tier, outcome)


def _brief(saw, most=1200):
    """Lo que vio la herramienta, recortado: cada caracter es tiempo del modelo."""
    import json
    text = json.dumps(saw, ensure_ascii=False, default=str)
    return text if len(text) <= most else text[:most] + "...(recortado)"
