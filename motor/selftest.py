"""Comprobarlo todo de una vez, en la maquina de verdad.

Por que existe: ALPHA se escribe en Linux y corre en Windows. PowerShell, las
teclas del sistema, CUDA, Whisper y el motor de voz NO se pueden ejecutar donde
se escriben, asi que las pruebas de siempre no los tocan. El resultado fue que
los fallos los encontraba el usuario, de uno en uno, usandolo.

Esto hace al reves: una pasada que prueba cada cosa que solo se puede probar
aqui, sigue aunque algo falle, y deja un informe. Un fallo tapado por el
anterior es el motivo de que esto tarde dias en vez de minutos.

Cada comprobacion devuelve (nombre, bien, detalle). Ninguna puede tumbar a las
demas: lo que revienta se cuenta y se sigue.
"""


import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GELA" / "ALPHA"


class Check:
    """Una comprobacion con su resultado."""

    def __init__(self, name, ok, detail="", seconds=0.0):
        self.name, self.ok, self.detail, self.seconds = name, ok, detail, seconds

    def as_dict(self):
        return {"que": self.name, "bien": self.ok,
                "detalle": self.detail[:400], "segundos": round(self.seconds, 1)}


def run(name, work):
    """Ejecuta una comprobacion sin dejar que tumbe a las que vienen detras."""
    began = time.monotonic()
    try:
        ok, detail = work()
    except Exception as exc:                          # noqa: BLE001
        # Un Problem ya viene escrito para leerse; el nombre de la clase solo
        # estorba. De lo demas, el tipo es la mitad de la pista.
        ok = False
        detail = (str(exc) if type(exc).__name__ == "Problem"
                  else f"{type(exc).__name__}: {exc}")
    return Check(name, ok, str(detail), time.monotonic() - began)


# ───── Lo que solo se puede probar en Windows ─────────────────────────

def powershell(script, env=None):
    """PowerShell, con la salida legible. Devuelve (codigo, dicho)."""
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + script],
        env={**os.environ, **(env or {})}, capture_output=True, timeout=60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    said = (done.stdout or b"") + b" " + (done.stderr or b"")
    for how in ("utf-8", "cp1252", "latin-1"):
        try:
            return done.returncode, " ".join(said.decode(how).split())
        except UnicodeDecodeError:
            continue
    return done.returncode, "(no se entiende lo que dijo)"


def check_windows():
    if sys.platform != "win32":
        return False, "Esto no es Windows: " + platform.platform()
    return True, platform.platform()


def check_powershell():
    code, said = powershell("Write-Output $PSVersionTable.PSVersion.Major")
    return code == 0, "PowerShell " + (said or "sin version")


def check_screenshot():
    """La captura de verdad. Es la que llevaba meses rota sin que nadie mirase."""
    from .control import screenshot
    out = screenshot(HOME / "capturas")
    size = int(out.get("bytes", 0))
    Path(out["shot"]).unlink(missing_ok=True)       # No se deja basura.
    if size < 1000:
        return False, f"Guardo un PNG de {size} bytes: eso no es una pantalla."
    return True, f"{size // 1024} KB"


def check_media_keys():
    """Las teclas de medios. No cambian nada: se pulsa subir y bajar volumen."""
    from .control import press
    press("volume_up")
    press("volume_down")
    return True, "subir y bajar volumen responden"


def check_hotkey():
    """Que la tecla se pueda poner, y cual queda libre.

    En MOONBIM la de fabrica estaba cogida por otro programa y el informe lo
    dejaba ahi: un callejon. Hay otras tres, asi que se prueban todas y se dice
    cual esta libre, que es lo unico que se puede hacer al respecto.
    """
    from .hotkey import COMBOS, DEFAULT, listen, said, stop
    libres, cogidas = [], []
    # La de fabrica primero: si esa va, no hace falta molestar a las demas.
    for combo in [DEFAULT] + [k for k in COMBOS if k != DEFAULT]:
        try:
            puesta = listen(lambda: None, combo)
        finally:
            stop()
        (libres if puesta else cogidas).append(said(combo))
        if puesta and combo == DEFAULT:
            return True, "puesta: " + said(DEFAULT)
    if not libres:
        return False, ("Las cuatro combinaciones estan cogidas por otros "
                       "programas: " + ", ".join(cogidas))
    return False, (said(DEFAULT) + " ya la usa otro programa. Libres: "
                   + ", ".join(libres) + ". Elige una en Equipo.")


# ───── El oido, la voz y el motor ─────────────────────────────────────

def check_ear_installed():
    from .voice import ears_here
    here = ears_here()
    return bool(here), ("bajados: " + ", ".join(here)) if here else \
        "Ninguno. Ejecuta ACTIVAR_AUDIO.cmd."


def check_ear_works():
    """Transcribe un segundo de silencio. Prueba el camino entero."""
    from .voice import probe_voice
    out = probe_voice()
    if not out.get("ready"):
        return False, out.get("why") or "No ha transcrito."
    return True, "en " + str(out.get("device") or "?") + (
        " · " + out["why"] if out.get("why") else "")


def check_voice_installed():
    from .voice import speak_ready
    return speak_ready(), "" if speak_ready() else \
        "No esta. Ejecuta ACTIVAR_VOZ_NATURAL.cmd."


# Lo que pide la voz para caber en la tarjeta. Sale de sus pesos -3,0 GB en
# disco- mas lo que gasta al generar. Si no los encuentra, cae al procesador.
VOICE_NEEDS = 3.5


def check_room_on_card():
    """Si cabe la voz en la tarjeta, antes de pedirle que hable.

    En MOONBIM la comprobacion llenaba la grafica -Ollama, el oido, el modelo de
    vista- y despues le pedia a la voz que hablara. En 12 GB no caben las cuatro
    cosas a la vez, asi que la voz cayo al procesador y la comprobacion lo conto
    como un fallo suyo. Ahora se dice antes, que es cuando sirve de algo.
    """
    from .hardware import card
    got = card()
    if not got:
        return True, "sin tarjeta NVIDIA: todo va en el procesador"
    libre, total = got["free"], got["total"]
    dicho = f"{libre:.1f} GB libres de {total:.1f}"
    if libre >= VOICE_NEEDS:
        return True, dicho
    return False, (dicho + f". La voz pide unos {VOICE_NEEDS} y caera al "
                   "procesador. Suelta la grafica en Equipo y vuelve a "
                   "comprobar.")


def check_voice_speaks():
    """Dice una frase de verdad. Si esto va, el F5 no vuelve.

    En MOONBIM esto fallo con «No ha salido audio.» y 63,6 segundos. El motivo:
    la frase se paso del plazo porque la grafica estaba llena -Ollama, el oido y
    el modelo de vista- y la voz cayo al procesador. El informe no lo decia, asi
    que ahora dice donde quedo cargada y que la tarjeta puede ser la culpa.
    """
    from .voice import say, speak_state
    out = say("Comprobando la voz de ALPHA.")
    if not out:
        state = speak_state()
        why = state.get("why") or "No ha salido audio."
        if state.get("where"):
            why += f" Quedo cargada en {state['where']}."
        return False, why
    where = out.get("where") or "?"
    said = f"en {where}, {round(out.get('seconds', 0), 1)} s de audio"
    if where != "cuda":
        said += " — en el procesador cada frase tarda mucho"
    return True, said


def check_engine():
    from .local import diagnostics
    out = diagnostics()
    if not out.get("online"):
        return False, "Ollama no responde. Abrelo y vuelve a intentarlo."
    models = out.get("models") or []
    if not models:
        return False, "Ollama responde pero no tiene ningun modelo de conversar."
    return True, ", ".join(models) + (" · vista: si" if out.get("eyes") else
                                      " · sin modelo de vista")


def check_model_answers():
    """Una pregunta de verdad al modelo. Mide lo que tarda."""
    from .local import run_model
    from .conversation import SPOKEN
    ans, seconds = run_model(
        "qwen3:8b", SPOKEN.format(facts="", owner="quien prueba"),
        "Responde solo con la palabra: listo.", tokens=20)
    if not (ans or "").strip():
        return False, "El modelo no ha dicho nada."
    return True, f"{round(seconds, 1)} s · dijo: {ans.strip()[:60]}"


def check_vision():
    """Que el modelo de vista mire una captura de verdad."""
    from .control import screenshot
    from .local import look_at
    shot = screenshot(HOME / "capturas")
    try:
        said = look_at(Path(shot["shot"]).read_bytes(),
                       "Di en tres palabras que se ve.")
    finally:
        Path(shot["shot"]).unlink(missing_ok=True)
    text = (said.get("said") if isinstance(said, dict) else said) or ""
    if not str(text).strip():
        return False, "Miro la pantalla y no dijo nada."
    return True, str(text).strip()[:120]


# ───── La pasada entera ───────────────────────────────────────────────

# El orden importa: primero lo barato y lo que lo demas necesita, luego lo que
# tarda. Asi un informe cortado a medias ya dice algo.
CHECKS = (
    ("Windows", check_windows),
    ("PowerShell", check_powershell),
    ("Captura de pantalla", check_screenshot),
    ("Teclas de medios", check_media_keys),
    ("Tecla de llamada", check_hotkey),
    ("Oido instalado", check_ear_installed),
    ("Oido transcribiendo", check_ear_works),
    ("Sitio en la grafica", check_room_on_card),
    ("Voz natural instalada", check_voice_installed),
    ("Voz natural hablando", check_voice_speaks),
    ("Ollama y modelos", check_engine),
    ("El modelo contesta", check_model_answers),
    ("Mirar la pantalla", check_vision),
)


def everything(only=None):
    """Todas las comprobaciones, de una pasada. Ninguna detiene a las demas."""
    return [run(name, work) for name, work in CHECKS
            if not only or name in only]


def as_text(checks):
    lines = ["COMPROBACION DE ALPHA  ·  " +
             time.strftime("%d/%m/%Y %H:%M"), ""]
    mal = [c for c in checks if not c.ok]
    for c in checks:
        lines.append(("  BIEN  " if c.ok else "  MAL   ") + c.name.ljust(24)
                     + c.detail[:150])
    lines += ["", f"{len(checks) - len(mal)} de {len(checks)} bien."]
    if mal:
        lines += ["", "Lo que no funciona:"]
        lines += ["  - " + c.name + ": " + c.detail[:200] for c in mal]
    return "\n".join(lines)


def main():
    import json as _json
    checks = everything()
    text = as_text(checks)
    print(text)
    out = HOME / "comprobacion.json"
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(_json.dumps(
            {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "checks": [c.as_dict() for c in checks]},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("\nGuardado en", out)
    except OSError as exc:
        print("\nNo se ha podido guardar el informe:", exc)
    return 0 if all(c.ok for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
