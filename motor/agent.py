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
from .outside import spoken_weather, weather, wiki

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


def catalogue(projects, memory, launch):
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
        clean[name] = str(value).strip()[:400].replace("\n", " ")
    return clean


RULES = """Eres ALPHA, el asistente de {owner}. Hablas en español, en corto.

Tienes herramientas. Usalas para averiguar antes de contestar, y encadena las
que hagan falta: mira el resultado de una antes de pedir la siguiente.

Reglas que no se saltan:
- No inventes datos del usuario. Si no lo sabes, usa una herramienta o dilo.
- No inventes fechas. Si no dijo cuando, deja la fecha vacia.
- Cuando ya sepas lo que hace falta, contesta sin pedir mas herramientas.
- Si una herramienta falla, dilo tal cual; no lo rellenes con lo que supones.
{facts}"""


def think(ask, model, skills, projects, memory, pid, heard, facts="", owner="usuario",
          steps=STEPS, watch=None):
    """Una peticion entera: el modelo planifica, encadena y contesta.

    `ask` es run_tools. `watch(name, tier, outcome)` recibe cada paso para la
    bitacora: se le pasa que herramienta y como acabo, nunca lo que decia.

    Devuelve {"answer", "did": [...], "asks": [...], "steps"}. `asks` son las
    herramientas de nivel "pedir" que el modelo quiso usar y NO se ejecutaron.
    """
    tools = declare(skills)
    talk = [{"role": "system", "content": RULES.format(owner=owner, facts=facts)},
            {"role": "user", "content": heard}]
    did, asks = [], []
    for step in range(steps):
        text, wanted, _ = ask(model, talk, tools)
        if not wanted:
            return {"answer": text, "did": did, "asks": asks, "steps": step + 1}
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
                talk.append({"role": "tool", "name": name, "content": str(exc)})
                _note(watch, name, skill.tier, exc.code)
                continue
            did.append({"tool": name, "tier": skill.tier,
                        "said": skill.tells(args, saw) if skill.tells else ""})
            talk.append({"role": "tool", "name": name, "content": _brief(saw)})
            _note(watch, name, skill.tier, "OK")
    # Se acabaron los pasos: se contesta con lo que haya, no se sigue en bucle.
    return {"answer": text or "Me he enredado. Preguntamelo de otra forma.",
            "did": did, "asks": asks, "steps": steps}


def _note(watch, name, tier, outcome):
    if watch:
        watch(name, tier, outcome)


def _brief(saw, most=1200):
    """Lo que vio la herramienta, recortado: cada caracter es tiempo del modelo."""
    import json
    text = json.dumps(saw, ensure_ascii=False, default=str)
    return text if len(text) <= most else text[:most] + "...(recortado)"
