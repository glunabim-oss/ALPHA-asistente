"""ALPHA para Windows. Punto de composición y ciclo de vida."""
import sqlite3
import threading
import webbrowser

from motor import VERSION
from motor.audit import Audit, AuditError
from motor.harness import Harness
from motor.local import diagnostics, pull_model, run_model
from motor.projects import Projects
from motor.server import LocalServer
from motor.services import Assistant, Engines
from motor.voice import ROOT, probe_voice, transcribe


def main():
    engines = Engines(diagnostics, pull_model, run_model, transcribe, probe_voice)
    try:
        audit = Audit(ROOT)
    except (OSError, sqlite3.Error, AuditError):
        print("AUDIT_UNAVAILABLE - No se pudo abrir o verificar audit.sqlite.")
        print("No borres los datos. Consulta la seccion de recuperacion en LEEME.txt.")
        return 1
    assistant = Assistant(Projects(ROOT), engines)
    with LocalServer(Harness(assistant, audit)) as server:
        print(f"ALPHA {VERSION} / GELA Engineering Lab")
        print("Deja esta ventana abierta mientras usas ALPHA. Cierra con Ctrl+C.")
        print("Si no se abre el navegador, pega esta direccion privada en este PC:\n" + server.link)
        threading.Timer(0.5, lambda: webbrowser.open(server.link, new=1)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
