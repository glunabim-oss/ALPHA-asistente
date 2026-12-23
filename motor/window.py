"""Ventana propia de ALPHA en Windows. Usa el navegador del sistema en modo aplicación.

La interfaz ya es local. Lo que falta para que ALPHA se comporte como un programa
de escritorio es una ventana sin barra de direcciones, con su propio perfil y con
un cierre que termine el servicio. Nada de esto envía datos fuera del equipo.
"""
import ctypes
from datetime import datetime
import os
from pathlib import Path
import subprocess

# Rutas habituales de instalación. No se busca en el directorio actual ni en PATH.
BROWSERS = (
    ("ProgramFiles(x86)", "Microsoft/Edge/Application/msedge.exe"),
    ("ProgramFiles", "Microsoft/Edge/Application/msedge.exe"),
    ("LOCALAPPDATA", "Microsoft/Edge/Application/msedge.exe"),
    ("ProgramFiles", "Google/Chrome/Application/chrome.exe"),
    ("ProgramFiles(x86)", "Google/Chrome/Application/chrome.exe"),
    ("LOCALAPPDATA", "Google/Chrome/Application/chrome.exe"),
)
LOG = "inicio.log"
LOG_LIMIT = 64 * 1024
MB_ERROR = 0x10 | 0x10000 | 0x40000
SW_MINIMIZE = 6
SW_RESTORE = 9
LOCK = "alpha.lock"


def find_browser():
    """Primer navegador conocido que exista. Edge viene con Windows 11."""
    for key, name in BROWSERS:
        base = os.environ.get(key)
        if not base:
            continue
        program = Path(base) / name
        try:
            if program.is_absolute() and program.is_file():
                return program
        except OSError:
            continue
    return None


def open_window(link: str, profile: Path, size: str = "1280,880"):
    """Abre ALPHA en su propia ventana. Devuelve el proceso, o None si no se pudo."""
    program = find_browser()
    if program is None:
        return None
    try:
        profile.mkdir(parents=True, exist_ok=True)
        return subprocess.Popen(
            [str(program), "--app=" + link, "--user-data-dir=" + str(profile),
             "--window-size=" + size, "--no-first-run", "--no-default-browser-check",
             "--disable-background-mode"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, ValueError):
        return None


def claim_single_instance(root: Path):
    """Reserva el turno de ALPHA en este perfil. Devuelve el archivo abierto, o None.

    El bloqueo lo mantiene el sistema mientras viva el proceso, así que una caída
    no deja a ALPHA sin poder abrirse. El archivo no guarda nada.
    """
    root.mkdir(parents=True, exist_ok=True)
    try:
        handle = open(root / LOCK, "a+b")
    except OSError:
        return None
    try:
        lock_exclusively(handle)
    except (OSError, ImportError, ValueError):
        handle.close()
        return None
    return handle


def lock_exclusively(handle):
    """Bloqueo sin espera. Falla si otra instancia ya lo tiene."""
    try:
        import msvcrt
    except ImportError:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    else:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)


def focus_existing_window(title: str = "ALPHA") -> bool:
    """Trae al frente la ventana de la instancia que ya estaba abierta."""
    try:
        user32 = ctypes.windll.user32
        signature = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    except (AttributeError, OSError):
        return False
    found = []

    def visit(handle, _):
        length = user32.GetWindowTextLengthW(handle)
        if length and user32.IsWindowVisible(handle):
            text = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(handle, text, length + 1)
            if text.value.startswith(title):
                found.append(handle)
                return False
        return True

    try:
        user32.EnumWindows(signature(visit), None)
        for handle in found:
            user32.ShowWindow(handle, SW_RESTORE)
            user32.SetForegroundWindow(handle)
    except OSError:
        return False
    return bool(found)


def has_console() -> bool:
    """Falso cuando ALPHA se abre desde el acceso directo, que usa pythonw.exe."""
    try:
        return bool(ctypes.windll.kernel32.GetConsoleWindow())
    except (AttributeError, OSError):
        return False


def show_message(text: str, title: str = "ALPHA") -> bool:
    """Aviso visible cuando no hay consola donde leer el problema."""
    try:
        ctypes.windll.user32.MessageBoxW(None, text, title, MB_ERROR)
        return True
    except (AttributeError, OSError):
        return False


def record(root: Path, line: str):
    """Apunta el arranque en inicio.log. Nunca recibe el enlace ni su clave."""
    try:
        root.mkdir(parents=True, exist_ok=True)
        path = root / LOG
        mode = "w" if path.exists() and path.stat().st_size > LOG_LIMIT else "a"
        with open(path, mode, encoding="utf-8") as log:
            log.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {line}\n")
    except OSError:
        pass


def minimize_console():
    """Aparta la consola sin cerrarla. Sigue disponible para el diagnóstico."""
    try:
        handle = ctypes.windll.kernel32.GetConsoleWindow()
        if handle:
            ctypes.windll.user32.ShowWindow(handle, SW_MINIMIZE)
    except (AttributeError, OSError):
        pass


def close_with_window(window, server, harness, patience: float = 180):
    """Cerrar la ventana termina ALPHA, nunca a mitad de una operación en curso."""
    window.wait()
    harness.wait_until_idle(patience)
    server.shutdown()
