"""ALPHA para Windows. Punto de composición y ciclo de vida."""
import sqlite3
import threading
from time import sleep
import webbrowser

from pathlib import Path

from motor import VERSION
from motor.contracts import File
from motor.audit import Audit, AuditError
from motor.harness import Harness
from motor.brain import brain_state, run_model, run_tools
from motor.local import (diagnostics, engine_state, pull_model, pull_state,
                         release_models)
from motor.cloud import forget_key, save_key
from motor.projects import Projects
from motor.server import LocalServer
from motor.services import Assistant, Engines
from motor.voice import (Ear, forget_device, ROOT, probe_voice,
                         retire_hearing, speak_state,
                         say as speak_aloud, stop_speaking, transcribe, warm_voice)
from motor.hotkey import (DEFAULT as HOTKEY, listen_anywhere,
                          state as hotkey_state, summon as called,
                          stop as stop_hotkey)
from motor.window import (claim_single_instance, close_with_window, focus_existing_window,
                          has_console, minimize_console, open_window, record, show_message)


def main():
    console = has_console()

    def say(line):
        """A la consola si existe, y siempre al registro de inicio."""
        print(line)
        record(ROOT, line)

    turn = claim_single_instance(ROOT)
    if turn is None:
        say("ALPHA ya esta abierto en este PC.")
        if focus_existing_window():
            return 0
        say("No se encontro la ventana de ALPHA.")
        if console:
            sleep(4)
        else:
            show_message("ALPHA ya está abierto en este PC.\n\nSi no encuentras su ventana en la "
                         "barra de tareas, ciérralo desde el Administrador de tareas y vuelve a "
                         "abrirlo.", "ALPHA ya está abierto")
        return 0
    try:
        def voice_of(text):
            """El audio de una frase, listo para el navegador.

            Si no hay voz natural se contesta con un dato, no con un fallo: la
            ventana usa entonces la del navegador. Muda nunca.
            """
            said = speak_aloud(text)
            if said is None:
                return {"natural": False, "why": speak_state().get("why", "")}
            try:
                data = Path(said["wav"]).read_bytes()
            except OSError:
                return {"natural": False, "why": "No se ha podido leer el audio."}
            return File(data, "audio/wav")

        engines = Engines(diagnostics, pull_model, run_model, transcribe, probe_voice,
                          engine_state, forget_device, voice_of, speak_state,
                          run_tools, Ear(), pull_state, release_models, stop_speaking,
                          brain_state, save_key, forget_key)
        # La tecla que llama a ALPHA desde donde estes. Lo que hace al pulsarla
        # se pone aqui, que es donde se sabe traer la ventana al frente.
        def summon():
            focus_existing_window("ALPHA")
            called()

        try:
            audit = Audit(ROOT)
        except (OSError, sqlite3.Error, AuditError):
            say("AUDIT_UNAVAILABLE - No se pudo abrir o verificar audit.sqlite.")
            say("No borres los datos. Consulta la seccion de recuperacion en LEEME.txt.")
            if not console:
                show_message("ALPHA no pudo abrir ni verificar su bitácora (AUDIT_UNAVAILABLE).\n\n"
                             "No borres los datos. Consulta la sección de recuperación de "
                             "LEEME.txt.", "ALPHA no pudo iniciarse")
            return 1
        projects = Projects(ROOT)
        assistant = Assistant(projects, engines)
        assistant.summon = summon
        harness = Harness(assistant, audit)
        # La tecla se pone al abrir, con lo que decidiste guardado. Si no se
        # puede poner, ALPHA funciona igual: solo que hay que buscar la ventana.
        # La voz se calienta al abrir: si no, la primera frase paga la carga
        # del modelo y sale por la voz de Windows.
        warm_voice()
        if projects.setting("hotkey_on") != "no":
            # Si la que quieres la tiene otro programa, ALPHA coge la siguiente
            # libre y te dice cual. Antes se rendia y te mandaba a elegir a
            # mano: una condicion con respuesta obvia no es una noticia.
            if listen_anywhere(summon, projects.setting("hotkey") or HOTKEY):
                state = hotkey_state()
                if state["moved"]:
                    say("Llamala con " + state["said"] + ". " + state["moved"]
                        + " la usa otro programa.")
                else:
                    say("Llamala con " + state["said"] + ".")
            else:
                say("Sin tecla de llamada: " + hotkey_state()["why"])
        with LocalServer(harness) as server:
            say(f"ALPHA {VERSION} / GELA Engineering Lab")
            window = open_window(server.link, ROOT / "ventana")
            if window is None:
                say("ALPHA se abrio en el navegador predeterminado.")
                print("Deja esta ventana abierta mientras usas ALPHA. Cierra con Ctrl+C.")
                # El enlace lleva la clave de esta sesion: a la consola, nunca al registro.
                print("Si no se abre el navegador, pega esta direccion privada en este PC:\n"
                      + server.link)
                threading.Timer(0.5, lambda: webbrowser.open(server.link, new=1)).start()
            else:
                say("ALPHA se abrio en su propia ventana. Al cerrarla termina el servicio.")
                if console:
                    print("Esta consola queda minimizada para el diagnostico. Cierra con Ctrl+C.")
                threading.Thread(target=close_with_window, args=(window, server, harness),
                                 daemon=True).start()
                minimize_console()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
        # La voz y el oido viven mientras ALPHA viva: hay que enterrarlos.
        if stop_speaking():
            say("Motor de voz cerrado.")
        if retire_hearing(force=True):
            say("Oido cerrado.")
        if stop_hotkey():
            say("Tecla de llamada soltada.")
        say("ALPHA se cerro.")
        return 0
    except Exception as failure:
        # Sin consola, un fallo de arranque seria invisible. Se anota el tipo, no la traza.
        say("ERROR DE INICIO - " + type(failure).__name__)
        if not console:
            show_message("ALPHA no pudo iniciarse (" + type(failure).__name__ + ").\n\n"
                         "Revisa inicio.log en la carpeta de datos de ALPHA.",
                         "ALPHA no pudo iniciarse")
        return 1
    finally:
        turn.close()


if __name__ == "__main__":
    raise SystemExit(main())
