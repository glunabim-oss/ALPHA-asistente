"""Puente con el intérprete aislado de voz. El audio solo viaja por stdin."""
import os
from pathlib import Path
import re
import subprocess
import time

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


# Donde corre Whisper. Se decide probando una vez y se recuerda, porque un
# CUDA a medias puede tumbar el proceso en cada frase.
DEVICE = ROOT / "whisper-small" / "motor"
# SHORT y SILENCE no son culpa del motor: son la grabacion.
NOT_THE_ENGINE = (2,)


# Por que se replegó. Sin esto el repliegue es silencioso: ALPHA funciona,
# pero nadie puede saber que le falto a la grafica.
WHY = ROOT / "whisper-small" / "motor-motivo"


def fallback_reason():
    try:
        return WHY.read_text(encoding="utf-8").strip()[:300] or None
    except OSError:
        return None


# En que se fue la ultima transcripcion. Diagnostico: si se pierde, da igual.
LAST_VOICE = {}
# Las etapas en el orden en que ocurren, y que se hace en cada una. No todas
# aparecen siempre: una prueba no tiene audio que leer.
LEGS = (("IMPORT", "cargar las bibliotecas"), ("DECODE", "leer el audio"),
        ("MODEL", "cargar el modelo"), ("INFER", "transcribir"), ("OUTPUT", None))
KINDS = {"--probar": "prueba", "--dictar": "dictado"}


def legs(stderr: bytes, total_ms: int) -> dict:
    """Los tramos de un proceso de voz, a partir de sus marcas de reloj.

    Cada marca es el reloj al empezar esa etapa, asi que un tramo es la resta
    de dos. Lo que el padre midio de mas es arrancar Python: ese tiempo existe
    y se cobra, aunque el proceso no lo vea.
    """
    clock = {}
    for line in stderr.decode("utf-8", "replace").splitlines():
        if line.startswith("ALPHA_MS"):
            parts = line.split()
            if len(parts) == 3 and parts[2].isdigit():
                clock.setdefault(parts[1], int(parts[2]))
    if "IMPORT" not in clock:
        return {}
    out = {"total_ms": total_ms, "startup_ms": max(0, total_ms - max(clock.values()))}
    # Emparejar etapas fijas perdia tiempo cuando una faltaba. Se emparejan las
    # que hay, en orden, y asi los tramos suman siempre el total.
    seen = [(stage, name) for stage, name in LEGS if stage in clock]
    for (stage, name), (following, _) in zip(seen, seen[1:]):
        out[name] = max(0, clock[following] - clock[stage])
    return out


def last_voice() -> dict:
    return dict(LAST_VOICE)


def explain(result):
    """La etapa en que murio, lo que dijo, y cuantas carpetas de CUDA habia.

    Ese ultimo numero separa dos causas que se parecen: que las bibliotecas no
    esten donde se buscan, y que esten pero no carguen.
    """
    problem = worker_failure(result)
    said = picked = None
    found = "?"
    for line in result.stderr.decode("utf-8", "replace").splitlines():
        if line.startswith("ALPHA_WHY"):
            said = line[len("ALPHA_WHY"):].strip()
        elif line.startswith("ALPHA_CUDA_DIRS"):
            found = line.split()[-1]
        elif line.strip() and not line.startswith("ALPHA_STEP"):
            picked = line.strip()
    return f"[{problem.code}] {said or picked or problem.args[0]} " \
           f"(carpetas de CUDA encontradas: {found})"


def chosen_device():
    try:
        said = DEVICE.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return said if said in ("cuda", "cpu") else None


def remember_device(name):
    try:
        DEVICE.write_text(name, encoding="utf-8")
    except OSError:
        pass  # Sin memoria del motor se vuelve a probar: lento, no roto.


def forget_device():
    """Volver a probar la grafica, por ejemplo tras instalar las bibliotecas."""
    for path in (DEVICE, WHY):
        try:
            path.unlink()
        except OSError:
            pass
    return {"ready": True}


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
    said = _run(b"", "--probar")
    if not said.startswith("ALPHA_PROBE_OK"):
        raise Problem("El motor no confirmó la comprobación.", "VOICE_OUTPUT", 502)
    return {"ready": True, "device": said.split()[-1] if " " in said else "cpu",
            "why": fallback_reason(), "remembered": chosen_device()}


def _attempt(data: bytes, mode: str, device: str):
    command = [str(PYVOICE), "-I", str(WORKER)]
    if mode:
        command.append(mode)
    try:
        return subprocess.run(command, input=data, capture_output=True,
                              timeout=180 if mode else 1800,
                              env={**os.environ, "ALPHA_WHISPER_DEVICE": device},
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise Problem("Se agotó el tiempo. Prueba un audio más corto.", "VOICE_TIMEOUT", 504) from None
    except OSError:
        raise Problem("No se pudo iniciar Python para voz.", "VOICE_START", 503) from None


def _run(data: bytes, mode: str) -> str:
    if not audio_ready():
        raise Problem("Activa primero el motor con ACTIVAR_AUDIO.cmd.", "VOICE_MISSING", 409)
    started = time.monotonic()
    known = chosen_device()
    # Sin respuesta previa se prueba la grafica una vez. Si no sale, se apunta
    # el repliegue y se repite en el procesador: lo peor que pasa es lo de antes.
    result = _attempt(data, mode, known or "cuda")
    if result.returncode and not known and result.returncode not in NOT_THE_ENGINE:
        remember_device("cpu")
        try:
            WHY.write_text(explain(result), encoding="utf-8")
        except OSError:
            pass
        result = _attempt(data, mode, "cpu")
    elif not result.returncode and not known:
        remember_device("cuda")
    if result.returncode:
        raise worker_failure(result)
    LAST_VOICE.clear()
    LAST_VOICE.update(legs(result.stderr, round((time.monotonic() - started) * 1000)),
                      device=known or chosen_device() or "cpu",
                      kind=KINDS.get(mode, "reunión"))
    try:
        words = result.stdout.decode("utf-8").strip()
    except UnicodeError:
        raise Problem("Respuesta ilegible del motor de voz.", "VOICE_OUTPUT", 502) from None
    if not words:
        raise Problem("No se detectó voz. Revisa el micrófono.", "VOICE_NO_SPEECH", 422)
    return words
