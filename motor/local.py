"""Adaptadores para diagnóstico de Windows y conversación con Ollama local."""
import base64
import http.client
import json
import socket
import threading
import time

from .contracts import Problem
from .hardware import inspect_hardware
from .voice import ROOT, audio_ready, last_voice

MODELS = ("qwen3:8b", "qwen3:4b")
# El que mira la pantalla. Va aparte porque no sirve para conversar y porque es
# una descarga mas, que solo tiene sentido si quieres que ALPHA vea.
EYES = "qwen2.5vl:7b"
HOST = socket.gethostname()


# Cuanto puede callarse Ollama entre linea y linea antes de darla por muerta.
PULL_QUIET = 180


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


def _tags():
    """Los nombres que Ollama tiene aqui, sin los que viven en otra maquina."""
    items = ask_server("tags").get("models")
    if not isinstance(items, list) or any(
            not isinstance(item, dict) or not isinstance(item.get("name"), str) for item in items):
        raise Problem("Ollama devolvió una lista de modelos ilegible.", "MODEL_LIST", 502)
    return [x["name"] for x in items
            if not x.get("remote_host") and not x.get("remote_model")]


def available():
    """Los que sirven para conversar. El de vista NO entra: no conversa."""
    here = _tags()
    return [m for m in MODELS if m in here]


def eyes_here():
    """Si el modelo que mira la pantalla esta instalado.

    Iba por available(), que filtra por MODELS, y el de vista no esta en MODELS
    porque no sirve para conversar. Asi que daba «no instalado» siempre: la
    descarga terminaba bien y la vista no funcionaba nunca. Hay que preguntar
    por los nombres de Ollama, no por la lista de conversar.
    """
    return EYES in _tags()


def unknown_models():
    """Lo que Ollama lista y ALPHA no reconoce. Para poder decir que hay."""
    return [n for n in _tags() if n not in MODELS and n != EYES]


def diagnostics():
    result = dict(host=HOST, audio=False, online=False, models=[], eyes=False,
                  others=[], path=str(ROOT))
    try:
        result["audio"] = audio_ready()
    except OSError:
        result["audio"] = None
    try:
        result["models"] = available()
        result["eyes"] = eyes_here()
        result["others"] = unknown_models()
        result["online"] = True
    except Problem as exc:
        result["model_error"] = exc.code
    result.update(inspect_hardware())
    if result["audio"] is None:
        result["warnings"].append("DIAG_VOICE")
    return result


# El desglose que Ollama devuelve de la ultima respuesta. Es un diagnostico:
# si se pierde al reiniciar, no pasa nada. Nunca guarda texto.
LAST = {}


def _seconds(value):
    """Ollama cuenta en nanosegundos."""
    return round(value / 1e9, 1) if isinstance(value, (int, float)) and value > 0 else None


def _breakdown(res):
    """En que se fue el tiempo: cargar el modelo, leer la pregunta o escribir.

    Esto es lo que distingue «tardo porque se estaba cargando» de «tarda
    siempre», y la velocidad de escritura dice sola si corre en la grafica.
    """
    count = res.get("eval_count")
    out = {"total_s": _seconds(res.get("total_duration")),
           "load_s": _seconds(res.get("load_duration")),
           "prompt_s": _seconds(res.get("prompt_eval_duration")),
           "answer_s": _seconds(res.get("eval_duration")),
           "words": count if isinstance(count, int) and count > 0 else None}
    if out["words"] and out["answer_s"]:
        out["rate"] = round(out["words"] / out["answer_s"], 1)
    return out


def engine_state():
    """Donde vive ahora el modelo: en la grafica o en la memoria del PC."""
    state = {"loaded": [], "last": dict(LAST), "voice": last_voice()}
    try:
        rows = ask_server("ps").get("models")
    except Problem as exc:
        state["error"] = exc.code
        return state
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        size, vram = row.get("size"), row.get("size_vram")
        if not isinstance(size, int) or not isinstance(vram, int) or size <= 0:
            continue
        share = vram / size
        state["loaded"].append({
            "name": row.get("name") if isinstance(row.get("name"), str) else "?",
            "gb": round(size / 1024 ** 3, 1), "gpu_gb": round(vram / 1024 ** 3, 1),
            # Ollama reparte: puede dejar parte en la grafica y parte en la RAM.
            "where": "gpu" if share > 0.95 else ("cpu" if share < 0.05 else "mixed"),
            "gpu_share": round(share * 100)})
    return state


# Cuanto se suelta el modelo, por para que es la llamada. El 0.18 venia de la
# entrega original, cuando ALPHA era un cuaderno que recitaba datos: para leer
# una fecha en voz alta no quieres imaginacion. Para conversar es muy bajo, y un
# asistente a 0.18 contesta siempre igual y suena a maquina. Nadie lo decidio
# para conversar: se heredo.
#
# Lo que SI esta decidido:
#   - Mirar una pantalla va casi en cero: leer un dialogo no se improvisa.
#   - Elegir herramienta va bajo: una llamada mal formada se descarta entera, y
#     mas imaginacion ahi es mas pasos tirados.
#   - Conversar va suelto, que es para lo que sirve.
#
# NO esta medido en MOONBIM. Es el rango normal para cada cosa, no un numero
# que yo haya visto funcionar con Qwen en su PC.
HEAT_TALK = 0.7            # Conversar.
HEAT_TOOLS = 0.35          # Elegir herramienta y contestar en la misma vuelta.
HEAT_LOOK = 0.1            # Leer una pantalla.


def run_tools(model, messages, tools, tokens=700):
    """Una vuelta del bucle de agente: o pide una herramienta, o contesta.

    Devuelve (texto, llamadas). Las llamadas son lo que el modelo QUIERE hacer,
    no lo que se ha hecho: quien decide si se ejecuta es el permiso, no el modelo.
    """
    if model not in MODELS or model not in available():
        raise Problem("Elige o descarga un modelo local en Equipo.", "MODEL_UNAVAILABLE", 409)
    start = time.monotonic()
    res = ask_server("chat", {
        "model": model, "stream": False, "think": False, "keep_alive": "30m",
        "options": {"num_ctx": 8192, "num_predict": tokens,
                    "temperature": HEAT_TOOLS},
        "messages": messages, "tools": tools,
    }, timeout=240)
    LAST.clear()
    LAST.update(_breakdown(res), model=model)
    said = res.get("message", {}) or {}
    asked = []
    for call in said.get("tool_calls") or ():
        func = (call or {}).get("function") or {}
        name = func.get("name")
        args = func.get("arguments")
        if isinstance(name, str) and isinstance(args, dict):
            asked.append((name, args))
    return said.get("content", "").strip(), asked, round(time.monotonic() - start, 1)


def run_model(model, system, prompt, tokens=950):
    if model not in MODELS or model not in available():
        raise Problem("Elige o descarga un modelo local en Equipo.", "MODEL_UNAVAILABLE", 409)
    start = time.monotonic()
    res = ask_server("chat", {
        # A los dos minutos Ollama descargaba el modelo, y el turno siguiente pagaba
        # su carga entera otra vez. En una conversacion eso es casi cada turno.
        "model": model, "stream": False, "think": False, "keep_alive": "30m",
        # 4096 se quedaba corto con 12 turnos mas el prompt mas los pasajes:
        # lo mas viejo se caia en silencio y ALPHA parecia olvidadiza.
        "options": {"num_ctx": 8192, "num_predict": tokens,
                    "temperature": HEAT_TALK},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    }, timeout=240)
    LAST.clear()
    LAST.update(_breakdown(res), model=model)
    ans = res.get("message", {}).get("content", "").strip()
    if not ans:
        raise Problem("Respuesta vacía del modelo. Intenta una consulta más breve.", "MODEL_EMPTY", 502)
    if res.get("done_reason") == "length":
        ans += "\n[Respuesta truncada por longitud. Revisar.]"
    return ans, round(time.monotonic() - start, 1)


def look_at(image: bytes, asked: str, tokens=500):
    """Lo que hay en una imagen, mirado por un modelo de este PC.

    La imagen no sale de aqui: va a Ollama, en 127.0.0.1. Ni se guarda mas alla
    de la captura, que ya esta en tu disco porque tu la pediste.
    """
    if not eyes_here():
        raise Problem(
            "Para que ALPHA vea la pantalla hace falta el modelo " + EYES
            + ". Puedes descargarlo en Equipo.", "EYES_MISSING", 409)
    start = time.monotonic()
    res = ask_server("chat", {
        "model": EYES, "stream": False, "think": False, "keep_alive": "10m",
        "options": {"num_ctx": 8192, "num_predict": tokens,
                    "temperature": HEAT_LOOK},
        "messages": [{"role": "user", "content": asked,
                      "images": [base64.b64encode(image).decode("ascii")]}],
    }, timeout=240)
    LAST.clear()
    LAST.update(_breakdown(res), model=EYES)
    seen = res.get("message", {}).get("content", "").strip()
    if not seen:
        raise Problem("El modelo no ha dicho nada de la imagen.", "EYES_EMPTY", 502)
    return seen, round(time.monotonic() - start, 1)


# Lo que va de una descarga. Baja en un hilo y la ventana pregunta: seis gigas
# sin decir nada no se distinguen de un cuelgue, y eso es lo que parecia.
PULL = {"model": "", "doing": "", "done": 0, "total": 0,
        "running": False, "ok": False, "why": ""}
PULL_LOCK = threading.Lock()


# Lo que pide el modelo de voz para caber en la grafica: 3 GB de pesos mas lo
# que gasta al generar. Medido sobre los ficheros del modelo, no inventado.
VOICE_GB = 3.5


def release_models():
    """Suelta lo que Ollama tenga en la grafica. Devuelve que solto.

    La grafica es de 12 GB y hay tres cosas que la quieren: el modelo que
    conversa (5,9 GB), el oido, y la voz (3,5 GB). Caben, pero justo, y hasta
    ahora no habia ninguna forma de pedirle a Ollama que soltara.
    """
    try:
        rows = ask_server("ps").get("models")
    except Problem:
        return {"freed": [], "why": "Ollama no responde."}
    freed = []
    for row in rows if isinstance(rows, list) else []:
        name = row.get("name") if isinstance(row, dict) else None
        if not isinstance(name, str) or not name:
            continue
        try:
            # keep_alive 0 es como se le dice a Ollama que lo descargue ya.
            ask_server("generate", {"model": name, "prompt": "",
                                    "keep_alive": 0}, timeout=30)
            freed.append(name)
        except Problem:
            pass
    return {"freed": freed, "why": ""}


def pull_state():
    with PULL_LOCK:
        return dict(PULL)


def _pull_lines(model):
    """Lo que Ollama va contando, linea a linea, mientras descarga."""
    cl = http.client.HTTPConnection("127.0.0.1", 11434, timeout=PULL_QUIET)
    try:
        cl.request("POST", "/api/pull",
                   json.dumps({"model": model, "stream": True}).encode(),
                   {"Content-Type": "application/json"})
        response = cl.getresponse()
        if response.status != 200:
            raise Problem("Ollama rechazó la descarga.", "MODEL_REJECTED", 502)
        for raw in response:
            raw = raw.strip()
            if raw:
                yield json.loads(raw)
    finally:
        cl.close()


def _pull_run(model):
    why, ok = "", False
    try:
        for step in _pull_lines(model):
            # Ollama cuenta cada capa por separado. Se ensena la que esta en
            # marcha: sumarlas daria un total que crece solo, que miente peor.
            if step.get("error"):
                why = " ".join(str(step["error"]).split())[:200]
                break
            with PULL_LOCK:
                PULL["doing"] = str(step.get("status", ""))[:80]
                if step.get("total"):
                    PULL["done"] = int(step.get("completed") or 0)
                    PULL["total"] = int(step["total"])
            if step.get("status") == "success":
                ok = True
    except Problem as exc:
        why = str(exc)
    except TimeoutError:
        why = "Ollama dejó de dar señales durante la descarga."
    except (OSError, http.client.HTTPException, ValueError) as exc:
        why = f"Se cortó la descarga ({type(exc).__name__})."
    with PULL_LOCK:
        PULL.update(running=False, ok=ok, why="" if ok else (why or "La descarga no terminó."))


def pull_model(model):
    """Arranca la descarga y vuelve. El avance se pregunta con pull_state()."""
    # El de la vista tambien se descarga desde aqui, pero no entra en MODELS:
    # no sirve para conversar, y ofrecerlo para eso seria confundir.
    if model not in MODELS and model != EYES:
        raise Problem("Modelo no admitido.", "MODEL_DENIED")
    with PULL_LOCK:
        if PULL["running"]:
            raise Problem("Ya hay una descarga en marcha.", "MODEL_BUSY", 409)
        PULL.update(model=model, doing="empezando", done=0, total=0,
                    running=True, ok=False, why="")
    thread = threading.Thread(target=_pull_run, args=(model,), daemon=True)
    thread.start()
    return {"started": True}
