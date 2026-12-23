"""Mandar en el PC: volumen, multimedia, bloquear, captura de pantalla.

Lo que harias con las teclas, dicho en voz alta. Nada de esto necesita modelo,
internet ni dependencias: son llamadas a Windows.

La regla de aqui: ALPHA no ejecuta texto. No hay ninguna orden que pase una
cadena a una consola. Cada cosa que sabe hacer es una funcion con nombre, y lo
unico que llega de fuera es CUAL de ellas y, como mucho, cuantas veces.
"""

import ctypes
import os
import subprocess
import sys
import time
from pathlib import Path

from .contracts import Problem

# Las teclas de verdad que tiene un teclado de Windows. Pulsarlas es lo mismo
# que las pulse ALPHA o que las pulses tu: no hay una via especial.
KEYS = {
    "volume_up": 0xAF, "volume_down": 0xAE, "volume_mute": 0xAD,
    "play_pause": 0xB3, "next_track": 0xB0, "previous_track": 0xB1,
    "stop_media": 0xB2,
}
KEYUP = 0x0002
MOST_PRESSES = 10          # Un "sube el volumen" no puede subirlo del todo.
STEP = 3                   # Cada pulsacion mueve un 2%: tres son un escalon comodo.


def press(key: str, times: int = 1):
    """Pulsar una tecla de medios. Solo las de la tabla, nunca una cualquiera."""
    code = KEYS.get(key)
    if code is None:
        raise Problem("Esa tecla no existe.", "KEY_DENIED", 400)
    times = max(1, min(int(times), MOST_PRESSES))
    if sys.platform != "win32":
        raise Problem("Esto solo funciona en Windows.", "ONLY_WINDOWS", 501)
    tap = ctypes.windll.user32.keybd_event
    for _ in range(times):
        tap(code, 0, 0, 0)
        tap(code, 0, KEYUP, 0)
        time.sleep(0.01)
    return {"key": key, "times": times}


def lock():
    """Bloquear la sesion. No cierra nada ni pierde trabajo."""
    if sys.platform != "win32":
        raise Problem("Esto solo funciona en Windows.", "ONLY_WINDOWS", 501)
    if not ctypes.windll.user32.LockWorkStation():
        raise Problem("Windows no ha dejado bloquear la sesion.", "LOCK_FAILED", 502)
    return {"locked": True}


# PowerShell que guarda lo que hay en la pantalla. Va escrito aqui entero y no
# admite nada de fuera: la ruta llega por una variable de entorno, no pegada al
# texto ni como argumento.
#
# Iba con "-Command <guion> -args <ruta>" y eso NUNCA funciono: con -Command,
# PowerShell lee todo lo que sigue como parte del guion, asi que "-args" era
# una palabra suelta en mitad de una expresion. $args solo existe con -File o
# en un bloque. El fallo decia «Token '-args' inesperado» y nadie lo leia,
# porque el motivo se tiraba.
#
# La primera linea fuerza UTF-8 en la salida: sin ella, las quejas de
# PowerShell llegan en la pagina de codigos de la consola y se leen «l?nea».
SHOT = (
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
    "$p=$env:ALPHA_SHOT;"
    "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen;"
    "$i=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
    "$g=[System.Drawing.Graphics]::FromImage($i);"
    "$g.CopyFromScreen($b.Left,$b.Top,0,0,$i.Size);"
    "$i.Save($p,[System.Drawing.Imaging.ImageFormat]::Png);"
    "$g.Dispose();$i.Dispose()"
)


def _words(raw):
    """Lo que dijo PowerShell, legible.

    Con UTF-8 forzado basta con utf-8; pero una version vieja de PowerShell, o
    un error de antes de esa primera linea, llega en la pagina de codigos de la
    consola. Probar las dos es mas barato que leer «Car?cter».
    """
    raw = raw or b""
    for how in ("utf-8", "cp1252", "latin-1"):
        try:
            return " ".join(raw.decode(how).split())
        except UnicodeDecodeError:
            continue
    return " ".join(raw.decode("utf-8", "replace").split())


def screenshot(folder: Path):
    """Una captura de la pantalla, guardada donde se le diga."""
    if sys.platform != "win32":
        raise Problem("Esto solo funciona en Windows.", "ONLY_WINDOWS", 501)
    folder = Path(folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise Problem("No se ha podido crear la carpeta de capturas.",
                      "SHOT_FOLDER", 500) from exc
    path = folder / time.strftime("pantalla-%Y%m%d-%H%M%S.png")
    try:
        done = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", SHOT],
            env={**os.environ, "ALPHA_SHOT": str(path)},
            capture_output=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Problem("La captura no ha salido.", "SHOT_FAILED", 502) from exc
    if done.returncode != 0 or not path.is_file():
        # Sin el motivo, «no ha salido» no deja nada que mirar. PowerShell lo
        # dice en stderr y lo estabamos tirando.
        said = _words(done.stderr)
        said = " ".join(said.split())[:200]
        raise Problem("La captura no ha salido." + (" " + said if said else
                      " PowerShell no ha dicho por qué."), "SHOT_FAILED", 502)
    return {"shot": str(path), "bytes": path.stat().st_size}
