"""Única entrada a operaciones locales. Las respuestas de los modelos son datos."""
from contextlib import contextmanager
from dataclasses import dataclass
import json
import re
import threading
from time import monotonic_ns, sleep
from types import MappingProxyType
from typing import Callable

from .audit import Audit, AuditError
from .audio import SIZES as EAR_SIZES
from .contracts import Problem
from .hotkey import DEFAULT, answered, state as hotkey_state
from .notice import noticed
from .actions import Actions
from .context import facts
from .launch import openable
from .memory import grounding, relevant
from . import papers
from . import VERSION
from .conversation import OUTCOMES, Conversation
from .services import Assistant

MIB = 1024 ** 2
FOUND = 24      # cuántos pasajes devuelve el buscador de la pantalla


@dataclass(frozen=True)
class Tool:
    fields: tuple[tuple[str, type], ...]
    execute: Callable
    heavy: bool = False
    binary: bool = False
    limit: int = 8 * MIB
    # Una herramienta callada no deja rastro en la caja negra. Es para UN caso:
    # el sondeo de la tecla, que la ventana hace cada pocos segundos y que casi
    # siempre contesta "nada". La caja negra recuerda lo que ALPHA hizo, y un
    # sondeo que no hizo nada la llenaria de latidos y falsearia la medicion.
    # Lo que importa —la pulsacion— se anota aparte, cuando ocurre.
    quiet: bool = False

    def decode(self, raw: bytes):
        if self.binary:
            if not raw:
                raise Problem("No llegó audio. Vuelve a grabar.", "VOICE_EMPTY")
            return raw
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            raise Problem("Solicitud ilegible.", "BAD_JSON") from None
        if type(data) is not dict or set(data) != {key for key, _ in self.fields}:
            raise Problem("Revisa los campos de la solicitud.", "BAD_FIELDS")
        for key, kind in self.fields:
            value = data[key]
            if type(value) is not kind:
                raise Problem("Tipo de dato incorrecto.", "BAD_TYPE")
            if kind is int and not ((1 if key == "id" else 0) <= value < 2**63 - 1):
                raise Problem("Identificador o revisión fuera de rango.", "BAD_NUMBER")
            if kind is str:
                try:
                    value.encode("utf-8")
                except UnicodeError:
                    raise Problem("Texto ilegible.", "BAD_TEXT") from None
        return data


def registry(app: Assistant, audit: Audit, talk: Conversation):
    """La lista es cerrada. No se resuelven rutas ni funciones a partir del texto recibido."""
    pid = (("id", int),)
    model = (("model", str),)
    engines, projects = app.engines, app.projects
    tools = {
        "open": Tool(pid, lambda d, _: projects.open(d["id"])),
        "create": Tool((("name", str),), lambda d, _: projects.create(d["name"])),
        "clear": Tool(pid, lambda d, _: projects.clear(d["id"])),
        "save": Tool(pid + (("revision", int), ("source", str), ("minutes", str), ("notes", str)),
                     lambda d, _: projects.save(d)),
        "word": Tool(pid + (("which", int),), lambda d, _: app.export(d["id"], d["which"])),
        "letter": Tool(pid + (("model", str), ("kind", str), ("about", str),
                              ("to", str)),
                       lambda d, _: app.write_letter(d), heavy=True),
        "last_letter": Tool((), lambda d, _: app.last_letter()),
        "keep_letter": Tool((("draft", str),), lambda d, _: app.keep_letter(d["draft"])),
        "letter_word": Tool(pid + (("kind", str), ("draft", str)),
                            lambda d, _: app.letter_word(d)),
        # Guardar la reunión abierta y volver a abrir una guardada: antes empezar otra
        # borraba la anterior, y lo que no se hubiera descargado se perdía.
        "keep": Tool(pid + (("title", str), ("which", int)),
                     lambda d, _: projects.keep_meeting(d["id"], d["title"], d["which"])),
        "meeting": Tool(pid + (("which", int),),
                        lambda d, _: projects.meeting(d["id"], d["which"])),
        "pending": Tool(pid, lambda d, _: projects.pending(d["id"])),
        "agenda": Tool((("scope", str),), lambda d, _: projects.agenda(d["scope"])),
        # Proponer y apuntar son dos herramientas a propósito: lo que el modelo saca
        # del acta no se guarda hasta que alguien lo marca.
        # Cerrar la reunion: acta, pendientes y correo de una vez. Pesada de
        # verdad -tres llamadas al modelo- asi que ocupa la unica plaza, igual
        # que cualquiera de las tres por separado.
        "close_meeting": Tool(pid + (("model", str),),
                              lambda d, _: app.close_meeting(d), heavy=True),
        "propose": Tool(model + (("source", str),),
                        lambda d, _: app.propose(d["model"], d["source"]), heavy=True),
        "remind": Tool(pid + (("text", str), ("due", str)),
                       lambda d, _: projects.add_pending(d["id"], d["text"], d["due"])),
        # Corregir y quitar: hasta ahora todo se podia crear y nada deshacer, y un
        # pendiente mal dictado solo salia dandolo por hecho sin estarlo.
        "fix": Tool(pid + (("which", int), ("said", str)),
                    lambda d, _: projects.fix_pending(d["id"], d["which"], d["said"])),
        "forget": Tool(pid + (("which", int),),
                       lambda d, _: projects.drop_pending(d["id"], d["which"])),
        "discard": Tool(pid + (("which", int),),
                        lambda d, _: projects.drop_meeting(d["id"], d["which"])),
        "set_folder": Tool(pid + (("folder", str),),
                           lambda d, _: projects.set_folder(d["id"], d["folder"])),
        # La voz de ALPHA. Va en la plaza pesada a proposito: comparte la
        # tarjeta con Whisper, y en una conversacion van uno detras de otro.
        # Lo unico que ejecuta una herramienta irreversible, y solo despues
        # de que el usuario la haya visto escrita y la haya aprobado.
        "confirm": Tool(pid + (("tool", str), ("args", str)),
                        lambda d, _: app.confirm(d)),
        "noticed": Tool((), lambda d, _: noticed(projects)),
        "called": Tool((), lambda d, _: answered(), quiet=True),
        "hotkey": Tool((), lambda d, _: {
            **hotkey_state(), "want": projects.setting("hotkey") or DEFAULT}),
        "save_hotkey": Tool((("combo", str), ("on", bool)),
                            lambda d, _: app.set_hotkey(d["combo"], d["on"])),
        "living_ear": Tool((), lambda d, _: {
            "on": projects.setting("living_ear") != "no",
            "sizes": EAR_SIZES,
            **(engines.ear.state() if engines.ear else {})}),
        "save_living_ear": Tool((("on", bool),),
                                lambda d, _: app.set_living_ear(d["on"])),
        "voice_tools": Tool((), lambda d, _: {
            "on": projects.setting("voice_tools") != "no"}),
        "save_voice_tools": Tool((("on", bool),), lambda d, _: {
            "on": projects.save_setting(
                "voice_tools", "si" if d["on"] else "no") == "si"}),
        "outside": Tool((), lambda d, _: projects.outside()),
        "save_outside": Tool((("allowed", bool), ("place", str)),
                             lambda d, _: projects.save_outside(d["allowed"], d["place"])),
        "say": Tool((("text", str),), lambda d, _: engines.say(d["text"]), heavy=True),
        "voice_state": Tool((), lambda d, _: engines.speak_state()),
        "openable": Tool((), lambda d, _: {"things": [
            {"name": t.name, "kind": t.kind} for t in openable(projects)]}),
        "rename": Tool(pid + (("name", str),),
                       lambda d, _: projects.rename(d["id"], d["name"])),
        "remove": Tool(pid, lambda d, _: projects.remove(d["id"])),
        "backup": Tool((), lambda d, _: app.backup(), heavy=True),
        # El aviso de lo que vence: lo pregunta la ventana cada poco.
        # Un documento entra en dos pasos: leerlo (bytes, sin nombre) y guardarlo
        # (nombre y texto ya leído). Así el binario viaja por la puerta que ya existe.
        # Buscar tenía que escribirse en el chat. Aquí tiene puerta propia.
        # Lo que tarda ALPHA en esta máquina, medido por ella misma.
        "timings": Tool((), lambda d, _: {"timings": audit.timings(), "version": VERSION}),
        "unnote": Tool(pid + (("which", int),),
                       lambda d, _: projects.drop_note(d["id"], d["which"])),
        "find": Tool((("words", str),),
                     lambda d, _: {"found": app.memory.search(d["words"], limit=FOUND),
                                   "limit": FOUND}),
        "read": Tool((), lambda data, _: {"text": papers.read(data)},
                     binary=True, limit=16 * MIB),
        "paper": Tool(pid + (("name", str), ("text", str)),
                      lambda d, _: projects.add_paper(d["id"], d["name"], d["text"])),
        "unpaper": Tool(pid + (("which", int),),
                        lambda d, _: projects.drop_paper(d["id"], d["which"])),
        "ring": Tool((), lambda d, _: {"ringing": projects.ringing()}),
        "rung": Tool((("which", int),), lambda d, _: projects.rung(d["which"])),
        "finish": Tool(pid + (("which", int),),
                       lambda d, _: projects.finish_pending(d["id"], d["which"])),
        "owner": Tool((), lambda d, _: {"owner": projects.owner()}),
        "remember": Tool((("name", str), ("about", str)),
                         lambda d, _: projects.save_owner(d["name"], d["about"])),
        "diagnostic": Tool((), lambda d, _: engines.diagnose()),
        # Un solo archivo con todo lo que hace falta para entender un fallo:
        # la maquina, lo que esta cargado, la bitacora reciente y el motivo de
        # cada fallo. Antes habia que pedir capturas.
        "blackbox": Tool((), lambda d, _: app.blackbox(audit)),
        # Donde corre el modelo y en que se fue el tiempo de la ultima respuesta.
        # El oído va con el motor y no aparte: la pregunta que contesta esto es
        # «quién ocupa la gráfica», y el oído es uno de los tres inquilinos.
        "engine": Tool((), lambda d, _: dict(
            engines.engine_state(),
            ear=engines.ear.state() if engines.ear is not None else {},
            voice_engine=engines.speak_state())),
        # Olvidar lo decidido sobre la grafica, para volver a probarla.
        "retry_gpu": Tool((), lambda d, _: engines.retry_gpu()),
        # Donde piensa ALPHA: la nube o este PC. El estado NUNCA lleva la clave
        # dentro, solo si hay una; y el gasto de la ultima vuelta, en dolares.
        "brain": Tool((), lambda d, _: dict(engines.brain_state(),
                                            chosen=projects.setting("brain_model") or "")),
        # La clave se guarda en la carpeta del usuario. La bitacora apunta que
        # se guardo, con su codigo, nunca el valor: aqui solo entra la accion.
        "save_key": Tool((("key", str),), lambda d, _: engines.save_key(d["key"]),
                         heavy=True),
        "forget_key": Tool((), lambda d, _: engines.forget_key()),
        "probe": Tool((), lambda d, _: engines.probe_voice(), heavy=True),
        "audit": Tool((), lambda d, run: audit.report(exclude=run), heavy=True),
        "chat": Tool(pid + model + (("question", str),), lambda d, _: app.chat(d), heavy=True),
        "minutes": Tool(model + (("source", str),),
                        lambda d, _: {"text": app.draft(d["model"], d["source"])}, heavy=True),
        "pull": Tool(model, lambda d, _: engines.pull(d["model"])),
        # Callada, como "called" y por lo mismo: mientras bajan seis gigas la
        # ventana pregunta cada segundo y medio, y eso no es nada que ALPHA
        # haya hecho. Lo que si queda anotado es la descarga.
        "pull_state": Tool((), lambda d, _: engines.pull_state(), quiet=True),
        "release_gpu": Tool((), lambda d, _: app.release_gpu()),
        # Donde piensa se guarda, por la misma razon que el oido: si no, cada
        # vez que abrieras ALPHA volveria al modelo del PC sin decirte nada, y
        # creerias que la nube va cuando no la esta usando.
        "save_brain": Tool((("model", str),), lambda d, _: {
            "model": projects.save_setting("brain_model", d["model"])}),
        # El oido elegido se guarda: si no, volveria a "small" al reiniciar y
        # el usuario pagaria la descarga para nada.
        "save_ear_size": Tool((("size", str),), lambda d, _: {
            # Primero se prueba el cambio: si ese oido no esta, no se guarda.
            # Guardar antes dejaba una eleccion rota que volvia en cada arranque.
            "size": projects.save_setting("ear_size", engines.ear.size(d["size"]))}),
        "pull_ear": Tool((("size", str),), lambda d, _: engines.ear.pull(d["size"])),
        "ear_pull_state": Tool((), lambda d, _: engines.ear.pull_state(), quiet=True),
        "audio": Tool((), lambda data, _: {"text": engines.transcribe(data, dictate=False)},
                      heavy=True, binary=True, limit=128 * MIB),
        "dictate": Tool((), lambda data, _: {"text": engines.transcribe(data, dictate=True)},
                        heavy=True, binary=True, limit=8 * MIB),
        # La voz no pasa por el intérprete de órdenes ni toca los proyectos.
        "converse": Tool((("id", int), ("session", str), ("model", str), ("heard", str)),
                         lambda d, _: talk.speak(d), heavy=True),
        # Colgar nunca es una tarea pesada: debe funcionar con un turno en vuelo.
        "hush": Tool((("session", str),), lambda d, _: talk.stop(d["session"])),
        "spoken": Tool((("session", str), ("turn", int), ("outcome", str)),
                       lambda d, _: talk.played(d)),
        "quit": Tool((), lambda d, _: {"done": True}),
    }
    return MappingProxyType(tools)


def _step_code(step):
    """Un paso del bucle, en el alfabeto que admite la bitacora."""
    tier = {"mirar": "LOOK", "abrir": "OPEN", "escribir": "WRITE",
            "pedir": "ASKED", "?": "UNKNOWN"}.get(step.get("tier"), "UNKNOWN")
    code = re.sub("[^A-Z0-9_]", "", str(step.get("code", "")).upper())[:24] or "DONE"
    return ("STEP_" + tier + "_" + code)[:48]


class Harness:
    def __init__(self, app: Assistant, audit: Audit):
        self.audit = audit
        # Lo que decidiste sobre el oido vivo esta guardado; aplicarlo al abrir.
        # Sin esto, apagarlo duraba hasta cerrar ALPHA: la casilla salia
        # desmarcada —la lee del ajuste— y el oido arrancaba encendido igual.
        if app.engines.ear is not None:
            app.engines.ear.settle(app.projects.setting("ear_size") or "small")
            app.engines.ear.prefer(app.projects.setting("living_ear") != "no")
        self.talk = Conversation(app.engines.complete, Actions(app.projects).run,
                                 keep=app.projects.add_turn,
                                 recall=app.projects.spoken_context,
                                 facts=lambda pid: facts(app.projects.owner(),
                                                         app.projects.title(pid)),
                                 ground=lambda heard, spoken=False: grounding(
                                     relevant(app.memory, heard), spoken),
                                 reason=self._reason(app, audit),
                                 tools_on=lambda: app.projects.setting("voice_tools") != "no")
        self.tools = registry(app, audit, self.talk)
        self._lock = threading.Lock()
        self._heavy = False
        self._active = 0
        self._closing = False

    def _reason(self, app, audit):
        """El bucle de agente, hablando. None si no hay con que."""
        if app.engines.tools is None:
            return None

        def reason(pid, model, heard, extra, history=()):
            steps = []
            out = app.think_aloud(model, pid, heard, extra, history=history,
                                  watch=lambda name, tier, code: steps.append(
                                      {"tool": name, "tier": tier, "code": code}))
            out["steps"] = steps
            return out

        return reason

    @contextmanager
    def _slot(self, action: str, tool: Tool):
        with self._lock:
            if self._closing or (tool.heavy and self._heavy) or (action == "quit" and self._active):
                raise Problem("Hay una tarea en curso. Espera a que termine.", "BUSY", 409)
            self._active += 1
            if tool.heavy:
                self._heavy = True
            if action == "quit":
                self._closing = True
        done = False
        try:
            yield
            done = True
        finally:
            with self._lock:
                self._active -= 1
                if tool.heavy:
                    self._heavy = False
                # Un cierre que no llegó a completarse no puede dejar la plaza tomada.
                if action == "quit" and not done:
                    self._closing = False

    def wait_until_idle(self, seconds: float) -> bool:
        """Espera a que no quede ninguna operación en curso, hasta agotar el plazo."""
        deadline = monotonic_ns() + int(seconds * 1_000_000_000)
        while True:
            with self._lock:
                if not self._active:
                    return True
            if monotonic_ns() >= deadline:
                return False
            sleep(0.1)

    def run(self, run_id: str, route: str, size: int, read: Callable[[int], bytes]):
        started = monotonic_ns()
        tool = self.tools.get(route)
        action = route if tool else "unknown"

        quiet = tool is not None and tool.quiet

        def event(phase, code):
            if quiet:
                return
            ms = (monotonic_ns() - started) // 1_000_000
            self.audit.append(run_id, action, phase, code, ms)

        executing = False
        try:
            event("START", "RECEIVED")
            try:
                if tool is None:
                    raise Problem("Acción no disponible.", "TOOL_DENIED", 404)
                if size < 0 or size > tool.limit:
                    raise Problem(f"Tamaño no admitido. Límite de {tool.limit // MIB} MB.",
                                  "SIZE_LIMIT", 413)
                with self._slot(action, tool):
                    raw = read(size)
                    if len(raw) != size:
                        raise Problem("La solicitud llegó incompleta.", "SHORT_READ")
                    data = tool.decode(raw)
                    if action == "spoken":
                        # Cada final de lectura se audita por su nombre: sonó, se cortó o falló.
                        action = OUTCOMES.get(data["outcome"], action)
                    if action == "chat":
                        # Clasificar solo los comandos conocidos, jamás registrar el texto.
                        command = data["question"].strip().partition(" ")[0].lower()
                        action = {"/nota": "note_add", "/notas": "notes_read",
                                  "/ayuda": "help"}.get(command, "chat")
                    event("RUN", "VALIDATED")
                    executing = True
                    result = tool.execute(data, run_id)
                    # Si la voz ejecutó una orden, la bitácora dice cuál; nunca el texto.
                    acted = result.get("acted") if isinstance(result, dict) else None
                    event("OK", acted if isinstance(acted, str) else "DONE")
                    # Si el modelo encadeno herramientas, cada paso deja su
                    # propio rastro: cual, de que nivel y como acabo. Nunca
                    # que decia.
                    for step in (result.get("steps") or ()) if isinstance(result, dict) else ():
                        self.audit.append(run_id, "agent_step", "OK",
                                          _step_code(step), 0)
                    return result
            except Problem as exc:
                event("ERROR" if executing else "REJECT", exc.code)
                raise
            except AuditError:
                raise
            except TimeoutError:
                event("ERROR", "READ_TIMEOUT")
                raise Problem("Se agotó el tiempo de espera.", "READ_TIMEOUT", 408) from None
            except Exception:
                event("ERROR", "INTERNAL")
                raise Problem("La operación falló. Consulta la bitácora en Equipo.", "INTERNAL", 500) from None
        except AuditError:
            message = ("No pude registrar el resultado. Revisa los cambios antes de repetir la operación."
                       if executing else "No pude verificar la bitácora. Se detuvo la operación.")
            raise Problem(message, "AUDIT_UNAVAILABLE", 503) from None
