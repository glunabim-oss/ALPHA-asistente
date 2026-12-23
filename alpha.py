"""ALPHA para Windows. Punto de composición y ciclo de vida."""
import sqlite3
import threading
from time import sleep
import webbrowser

from motor import VERSION
from motor.audit import Audit, AuditError
from motor.harness import Harness
from motor.local import diagnostics, pull_model, run_model
from motor.projects import Projects
from motor.server import LocalServer
from motor.services import Assistant, Engines
from motor.voice import ROOT, probe_voice, transcribe
from motor.window import (claim_single_instance, close_with_window, focus_existing_window,
                          minimize_console, open_window)


def main():
    turn = claim_single_instance(ROOT)
    if turn is None:
        print("ALPHA ya esta abierto en este PC.")
        if not focus_existing_window():
            print("Busca la ventana de ALPHA en la barra de tareas.")
            sleep(4)
        return 0
    engines = Engines(diagnostics, pull_model, run_model, transcribe, probe_voice)
    try:
        audit = Audit(ROOT)
    except (OSError, sqlite3.Error, AuditError):
        print("AUDIT_UNAVAILABLE - No se pudo abrir o verificar audit.sqlite.")
        print("No borres los datos. Consulta la seccion de recuperacion en LEEME.txt.")
        return 1
    assistant = Assistant(Projects(ROOT), engines)
    harness = Harness(assistant, audit)
    with LocalServer(harness) as server:
        print(f"ALPHA {VERSION} / GELA Engineering Lab")
        window = open_window(server.link, ROOT / "ventana")
        if window is None:
            print("Deja esta ventana abierta mientras usas ALPHA. Cierra con Ctrl+C.")
            print("Si no se abre el navegador, pega esta direccion privada en este PC:\n" + server.link)
            threading.Timer(0.5, lambda: webbrowser.open(server.link, new=1)).start()
        else:
            print("ALPHA se abrio en su propia ventana. Al cerrarla termina el servicio.")
            print("Esta consola queda minimizada para el diagnostico. Cierra con Ctrl+C.")
            threading.Thread(target=close_with_window, args=(window, server, harness),
                             daemon=True).start()
            minimize_console()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    turn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
