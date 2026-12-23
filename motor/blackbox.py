"""Lo que fallo de verdad, para poder contarlo.

La bitacora guarda QUE se hizo y COMO acabo, sin contenido: esa es su virtud y
por eso aguanta como registro. Pero cuando algo falla, el motivo -"Whisper no
pudo abrir el modelo local (ValueError)"- vivia solo en la pantalla, y se
perdia en cuanto el usuario seguia trabajando. Quien tiene que arreglarlo
acababa pidiendole capturas.

Esto guarda los ultimos fallos con su motivo, en memoria, unidos a la bitacora
por el run_id. No toca el disco y no guarda nada de lo que el usuario escribe
o dicta: solo la accion, el codigo, el motivo y la hora.
"""

import threading
import time

KEEP = 60          # Los ultimos fallos. Mas no se leen; menos no alcanza.
WHY = 300          # Lo que se guarda de un motivo.

FAILS = []
LOCK = threading.Lock()


def note(run_id, action, code, why, status=0):
    """Apunta un fallo. Lo llama quien contesta, no quien falla."""
    row = {"run_id": str(run_id or "")[:32], "action": str(action or "")[:40],
           "code": str(code or "")[:48], "status": int(status or 0),
           "why": " ".join(str(why or "").split())[:WHY],
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with LOCK:
        FAILS.append(row)
        del FAILS[:-KEEP]
    return row


def recent(limit=KEEP):
    with LOCK:
        return FAILS[-limit:][::-1]


def forget():
    with LOCK:
        FAILS.clear()
