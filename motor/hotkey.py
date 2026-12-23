"""Llamar a ALPHA sin buscar la ventana.

Hasta ahora ALPHA era una ventana que abrias. Un asistente que esta ahi se
llama desde donde estes trabajando, con Revit delante y sin soltar el raton.

Esto registra una combinacion en todo Windows. Cuando la pulsas: se trae la
ventana al frente y se deja dicho que la llamaste. La ventana lo recoge y abre
la conversacion.

Dos cosas a proposito:

- La combinacion sale de una tabla cerrada, no de un texto libre. Registrar
  cualquier tecla que alguien escriba es pedirle a Windows que secuestre, por
  ejemplo, Ctrl+C para todo el sistema.
- Fuera de Windows no hace nada y lo dice. No se finge.
"""

import ctypes
import threading
import time

# Arriba a proposito: importarlo dentro de una funcion hace que `ctypes` sea
# local en toda ella, y entonces la primera linea que lo use revienta.
try:
    import ctypes.wintypes
except (ImportError, ValueError):      # Fuera de Windows no existe.
    pass

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000       # Mantenerla pulsada no dispara mil veces.
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
HOTKEY_ID = 0xA1FA

# Lo que se puede pedir, y nada mas. La clave es lo que ve el usuario.
COMBOS = {
    "ctrl+alt+espacio": (MOD_CONTROL | MOD_ALT, 0x20, "Ctrl + Alt + Espacio"),
    "ctrl+alt+a": (MOD_CONTROL | MOD_ALT, 0x41, "Ctrl + Alt + A"),
    "ctrl+shift+espacio": (MOD_CONTROL | MOD_SHIFT, 0x20, "Ctrl + Mayús + Espacio"),
    "alt+espacio": (MOD_ALT, 0x20, "Alt + Espacio"),
}
DEFAULT = "ctrl+alt+espacio"

STATE = {"thread": None, "combo": "", "why": "", "id": 0, "moved": ""}


def said(combo: str) -> str:
    """Como se escribe la combinacion para que la leas."""
    return COMBOS.get(combo, COMBOS[DEFAULT])[2]


def state() -> dict:
    thread = STATE["thread"]
    return {"on": bool(thread and thread.is_alive()), "combo": STATE["combo"],
            "said": said(STATE["combo"] or DEFAULT), "why": STATE["why"],
            # Cual se pidio y no se pudo: la ventana lo dice una vez, para que
            # nadie se quede pulsando una tecla que ya no es la suya.
            "moved": STATE["moved"],
            "combos": {key: value[2] for key, value in COMBOS.items()}}


def _loop(mods, key, on_press, ready, got):
    """El hilo que registra y espera. Tiene que ser el MISMO que registro.

    Windows manda WM_HOTKEY a la cola del hilo que llamo a RegisterHotKey, asi
    que registrar en un sitio y esperar en otro no recibe nada nunca.
    """
    try:
        user32 = ctypes.windll.user32
        puesta = user32.RegisterHotKey(None, HOTKEY_ID, mods | MOD_NOREPEAT, key)
    except (AttributeError, OSError):
        STATE["why"] = "Esto solo funciona en Windows."
        ready.set()
        return
    if not puesta:
        # Lo normal: otro programa ya la tiene cogida.
        STATE["why"] = "Esa combinación ya la usa otro programa."
        ready.set()
        return
    # En CPython sobre Windows, get_ident() ES el id de hilo de Windows
    # (GetCurrentThreadId), que es lo que PostThreadMessageW necesita para
    # sacar a este hilo de GetMessageW al cerrar.
    STATE["id"] = threading.get_ident()
    STATE["why"] = ""
    got.set()                 # Puesta de verdad, no "no se quejo nadie".
    ready.set()
    try:
        message = ctypes.wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == WM_HOTKEY:
                try:
                    on_press()
                except Exception:                     # noqa: BLE001
                    # Que una llamada falle no desregistra la tecla: la
                    # siguiente vez vuelve a intentarlo.
                    pass
    finally:
        try:
            user32.UnregisterHotKey(None, HOTKEY_ID)
        except OSError:
            pass


def listen(on_press, combo: str = DEFAULT) -> bool:
    """Registra la combinacion. Devuelve si quedo puesta."""
    stop()
    if combo not in COMBOS:
        STATE["why"] = "No conozco esa combinación."
        return False
    mods, key, _ = COMBOS[combo]
    ready, got = threading.Event(), threading.Event()
    thread = threading.Thread(target=_loop, args=(mods, key, on_press, ready, got),
                              daemon=True, name="alpha-tecla")
    thread.start()
    ready.wait(timeout=5)
    # Se pregunta si quedo PUESTA, no si nadie dijo lo contrario. Dar por buena
    # la falta de queja decia que la tecla estaba registrada cuando el hilo se
    # habia caido antes de llegar a registrarla.
    if not got.is_set():
        STATE.update(thread=None, combo="")
        STATE["why"] = STATE["why"] or "La tecla no llegó a registrarse."
        return False
    STATE.update(thread=thread, combo=combo)
    return True


def listen_anywhere(on_press, prefer: str = DEFAULT) -> bool:
    """Pone la tecla, y si la quieren otros programas, coge la siguiente libre.

    Que una combinacion este cogida no es una noticia para nadie: es una
    condicion con una respuesta obvia. Hasta hoy ALPHA se lo contaba al usuario,
    el usuario se lo contaba a Claude, y Claude le decia que eligiera otra en
    Equipo. Tres pasos para algo que la maquina puede hacer sola.

    Devuelve si quedo puesta alguna. `state()["combo"]` dice cual, y
    `state()["moved"]` si no es la que se pidio.
    """
    for combo in [prefer] + [k for k in COMBOS if k != prefer]:
        if listen(on_press, combo):
            STATE["moved"] = "" if combo == prefer else said(prefer)
            return True
    STATE["moved"] = ""
    STATE["why"] = ("Las cuatro combinaciones estan cogidas por otros "
                    "programas. Cierra alguno y vuelve a abrir ALPHA.")
    return False


def stop() -> bool:
    """Suelta la combinacion. Al cerrar ALPHA, o al cambiarla."""
    thread, ident = STATE["thread"], STATE["id"]
    STATE.update(thread=None, id=0)
    if thread is None or not thread.is_alive():
        return False
    try:
        # Sacar al hilo de GetMessageW: sin esto se queda esperando para siempre.
        ctypes.windll.user32.PostThreadMessageW(ident, WM_QUIT, 0, 0)
    except (AttributeError, OSError):
        return False
    thread.join(timeout=3)
    return True


# ── Lo que la pulsacion deja dicho ───────────────────────────────────────────
# La ventana pregunta de vez en cuando si la llamaste. Ese sondeo NO se audita:
# la caja negra existe para recordar lo que ALPHA hizo, y un sondeo que
# contesta "nada" no hizo nada. Lo que SI se audita es la pulsacion, en el
# momento en que ocurre y por quien la causo.
CALLED = {"at": 0.0}


def summon():
    """La pulsacion. Deja dicho que la llamaste."""
    CALLED["at"] = time.time()


def answered() -> dict:
    """Si la llamaste desde la ultima vez que se pregunto. Lo consume."""
    at = CALLED["at"]
    CALLED["at"] = 0.0
    return {"called": bool(at)}
