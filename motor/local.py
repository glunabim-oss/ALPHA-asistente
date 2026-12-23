"""Adaptadores para diagnóstico de Windows y conversación con Ollama local."""
import http.client
import json
import socket
import time

from .contracts import Problem
from .hardware import inspect_hardware
from .voice import ROOT, audio_ready

MODELS = ("qwen3:8b", "qwen3:4b")
HOST = socket.gethostname()


def ask_server(path, body=None, timeout=4):
    # No proxies, no redirecciones, no endpoints externos.
    cl = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        raw = json.dumps(body).encode() if body is not None else None
        cl.request("POST" if body is not None else "GET", "/api/" + path, raw,
                   {"Content-Type": "application/json"})
        response = cl.getresponse()
        data = json.loads(response.read(8_000_000))
        if response.status != 200 or not isinstance(data, dict) or data.get("error"):
            raise Problem("Ollama rechazó la solicitud. Revisa el motor y el modelo en Equipo.", "MODEL_REJECTED", 502)
        return data
    except TimeoutError:
        raise Problem("Ollama tardó demasiado. Comprueba la carga de la GPU y vuelve a intentar.", "MODEL_TIMEOUT", 504)
    except (OSError, http.client.HTTPException, ValueError):
        raise Problem("No se pudo conectar con Ollama. Ábrelo en este PC y actualiza Equipo.", "MODEL_OFFLINE", 503)
    finally:
        cl.close()


def available():
    items = ask_server("tags").get("models")
    if not isinstance(items, list) or any(
            not isinstance(item, dict) or not isinstance(item.get("name"), str) for item in items):
        raise Problem("Ollama devolvió una lista de modelos ilegible.", "MODEL_LIST", 502)
    return [m for m in MODELS if any(x.get("name") == m and not x.get("remote_host")
                                    and not x.get("remote_model") for x in items)]


def diagnostics():
    result = dict(host=HOST, audio=False, online=False, models=[], path=str(ROOT))
    try:
        result["audio"] = audio_ready()
    except OSError:
        result["audio"] = None
    try:
        result["models"] = available()
        result["online"] = True
    except Problem as exc:
        result["model_error"] = exc.code
    result.update(inspect_hardware())
    if result["audio"] is None:
        result["warnings"].append("DIAG_VOICE")
    return result


def run_model(model, system, prompt, tokens=950):
    if model not in MODELS or model not in available():
        raise Problem("Elige o descarga un modelo local en Equipo.", "MODEL_UNAVAILABLE", 409)
    start = time.monotonic()
    res = ask_server("chat", {
        # A los dos minutos Ollama descargaba el modelo, y el turno siguiente pagaba
        # su carga entera otra vez. En una conversacion eso es casi cada turno.
        "model": model, "stream": False, "think": False, "keep_alive": "30m",
        "options": {"num_ctx": 4096, "num_predict": tokens, "temperature": 0.18},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    }, timeout=240)
    ans = res.get("message", {}).get("content", "").strip()
    if not ans:
        raise Problem("Respuesta vacía del modelo. Intenta una consulta más breve.", "MODEL_EMPTY", 502)
    if res.get("done_reason") == "length":
        ans += "\n[Respuesta truncada por longitud. Revisar.]"
    return ans, round(time.monotonic() - start, 1)


def pull_model(model):
    if model not in MODELS:
        raise Problem("Modelo no admitido.", "MODEL_DENIED")
    response = ask_server("pull", {"model": model, "stream": False}, timeout=3600)
    if response.get("status") != "success":
        raise Problem("Descarga pendiente. Revisa Ollama.", "MODEL_DOWNLOAD", 502)
    return {"ready": True}
