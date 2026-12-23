"""Puente con el intérprete aislado de voz. El audio solo viaja por stdin."""
import os
from pathlib import Path
import re
import subprocess

from .contracts import Problem

ROOT = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local/share"))) / "GELA" / "ALPHA"
PYVOICE = ROOT / "voz" / "Scripts" / "python.exe"
WORKER = Path(__file__).with_name("audio.py")
FAILURES = {
    "IMPORT": "No se pudieron cargar las bibliotecas de voz. Revisa el entorno de ACTIVAR_AUDIO.cmd.",
    "MODEL": "Whisper no pudo abrir el modelo local. Comprueba que terminó ACTIVAR_AUDIO.cmd.",
    "DECODE": "No se pudo decodificar el audio. Prueba un WAV PCM o vuelve a grabar.",
    "SHORT": "La grabación es muy corta. Habla durante unos segundos antes de detenerla.",
    "SILENCE": "La entrada es casi silenciosa. Revisa el dispositivo y el volumen del micrófono.",
    "INFER": "Whisper no pudo transcribir. Prueba una frase corta con memoria disponible.",
    "OUTPUT": "No se pudo recuperar el texto de Whisper.",
    "MEMORY": "No hay memoria suficiente. Cierra programas o divide el audio en tramos.",
}
ERROR_TYPES = {"ImportError", "ModuleNotFoundError", "RuntimeError", "TypeError",
               "FileNotFoundError", "ValueError", "PermissionError", "MemoryError",
               "InvalidDataError", "OSError", "AttributeError", "EOFError", "IndexError"}


def audio_ready():
    return PYVOICE.is_file() and (ROOT / "whisper-small" / "listo").is_file()


def worker_failure(result):
    # Nunca copiar stderr libre, que puede incluir rutas, nombres o contenido.
    markers = re.findall(rb"(?m)^ALPHA_STEP ([A-Z]+)(?: ([a-zA-Z]+))?\r?$", result.stderr)
    stage, kind = (s.decode("ascii") for s in markers[-1]) if markers else ("START", "")
    if stage not in FAILURES:
        stage = "START"
    detail = kind if kind in ERROR_TYPES else f"salida 0x{result.returncode & 0xffffffff:08X}"
    message = FAILURES.get(stage, "El proceso local de voz no pudo iniciarse.")
    return Problem(f"{message} ({detail})", "VOICE_" + stage, 422)


MARK = re.compile(r"(?m)^\[\d\d:\d\d:\d\d\]\s*")


def transcribe(data: bytes, *, dictate: bool = False) -> str:
    if not data:
        raise Problem("No llegó audio. Vuelve a grabar.", "VOICE_EMPTY")
    said = _run(data, "--dictar" if dictate else "")
    # Las marcas de tiempo solo sirven en un acta. En lo dictado y en lo hablado
    # acabarían en la pantalla, en la base y en lo que lee el modelo.
    return " ".join(MARK.sub("", said).split()) if dictate else said


def probe_voice() -> dict:
    """Ejercita la ruta local de inferencia sin abrir el micrófono."""
    if _run(b"", "--probar") != "ALPHA_PROBE_OK":
        raise Problem("El motor no confirmó la comprobación.", "VOICE_OUTPUT", 502)
    return {"ready": True}


def _run(data: bytes, mode: str) -> str:
    if not audio_ready():
        raise Problem("Activa primero el motor con ACTIVAR_AUDIO.cmd.", "VOICE_MISSING", 409)
    command = [str(PYVOICE), "-I", str(WORKER)]
    if mode:
        command.append(mode)
    try:
        result = subprocess.run(command, input=data, capture_output=True,
                                timeout=180 if mode else 1800,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise Problem("Se agotó el tiempo. Prueba un audio más corto.", "VOICE_TIMEOUT", 504) from None
    except OSError:
        raise Problem("No se pudo iniciar Python para voz.", "VOICE_START", 503) from None
    if result.returncode:
        raise worker_failure(result)
    try:
        words = result.stdout.decode("utf-8").strip()
    except UnicodeError:
        raise Problem("Respuesta ilegible del motor de voz.", "VOICE_OUTPUT", 502) from None
    if not words:
        raise Problem("No se detectó voz. Revisa el micrófono.", "VOICE_NO_SPEECH", 422)
    return words
