"""El cerebro en la nube: Claude por API, con el oido y la voz siempre en casa.

Por que existe: un 8B local no razona como un modelo frontera, y la diferencia
no se arregla afinando. Lo que SI se queda en tu PC es el audio: lo que dictas
y lo que ALPHA dice nunca sale de aqui. Lo que viaja es el texto ya transcrito.

Lo fragil de este archivo es la traduccion. ALPHA habla el formato de Ollama
(`tool_calls` dentro del mensaje, resultados con `role: "tool"`) y Claude habla
bloques (`tool_use`, `tool_result` emparejados por id). Esa traduccion es
funcion pura: diccionarios a diccionarios, sin red y sin SDK, para poder
probarla entera. El cliente va aparte y es la parte aburrida.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

from .contracts import Problem

# Los tres que ALPHA ofrece, con su precio oficial por millon de tokens:
# (entrada, salida, lectura de cache). Leidos de la pagina de precios, no de
# memoria. Estan aqui para poder decirte lo que llevas gastado en euros y no
# en "tokens", que no significa nada cuando miras la factura.
PRICES = {
    "claude-haiku-5-5":  (0.10, 0.50, 0.01),
    "claude-sonnet-5-6": (2.00, 10.00, 0.10),
    "claude-opus-5-6":   (4.00, 20.00, 0.20),
}
CLOUD = tuple(PRICES)
DEFAULT = "claude-sonnet-5-6"

# Cuanto se le deja generar. Con estos modelos el pensamiento SE FACTURA como
# salida y no se puede apagar, asi que 950 (lo que bastaba con Qwen) truncaba la
# respuesta a mitad. Se paga por lo generado, no por este techo.
ROOM_TALK = 4000
ROOM_TOOLS = 4000
# El esfuerzo: cuanto piensa antes de contestar. Hablando importa la espera mas
# que la profundidad; eligiendo herramienta, al reves.
EFFORT_TALK = "low"
EFFORT_TOOLS = "medium"

# La clave vive en el PC, en la carpeta del usuario, nunca en el repositorio ni
# en el proyecto. La variable de entorno manda si esta puesta.
KEY_FILE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "GELA" / "ALPHA" / "clave-nube.txt"

# Lo ultimo que costo una vuelta, para la tarjeta de Equipo.
LAST: dict = {}


def key_here() -> bool:
    """Si hay con que llamar a la nube. No lee la clave: solo mira si esta."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return True
    try:
        return bool(KEY_FILE.read_text(encoding="utf-8").strip())
    except OSError:
        return False


def _key() -> str:
    got = os.environ.get("ANTHROPIC_API_KEY") or ""
    if not got:
        try:
            got = KEY_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            got = ""
    if not got:
        raise Problem("No hay clave de la nube. Ponla en Equipo.", "NO_KEY", 409)
    return got


def save_key(value: str) -> dict:
    """Guardar la clave en la carpeta del usuario, solo para el usuario."""
    value = str(value or "").strip()
    if not value:
        raise Problem("La clave esta vacia.", "KEY_EMPTY", 400)
    if not value.startswith("sk-ant-"):
        raise Problem("Eso no parece una clave de Claude: empiezan por sk-ant-.",
                      "KEY_SHAPE", 400)
    try:
        KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
        KEY_FILE.write_text(value, encoding="utf-8")
        # En Windows la carpeta del usuario ya esta cerrada a los demas; esto es
        # por si el archivo acaba en un sitio con otros permisos.
        os.chmod(KEY_FILE, 0o600)
    except OSError as exc:
        raise Problem(f"No se ha podido guardar la clave: {exc}", "KEY_SAVE", 500) from exc
    return {"saved": True, "where": str(KEY_FILE)}


def forget_key() -> dict:
    """Quitar la clave. Sin ella ALPHA vuelve al modelo de tu PC."""
    try:
        KEY_FILE.unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise Problem(f"No se ha podido borrar la clave: {exc}", "KEY_DROP", 500) from exc
    return {"saved": False}


# ---------------------------------------------------------------- traduccion

def tools_for_claude(tools) -> list:
    """Las herramientas de ALPHA, en el formato de Claude.

    Ollama:  {"type": "function", "function": {"name", "description", "parameters"}}
    Claude:  {"name", "description", "input_schema"}

    El orden se respeta tal cual: cambiarlo tiraria la cache de prompt, que es
    de donde sale casi todo el ahorro.
    """
    out = []
    for tool in tools or ():
        func = (tool or {}).get("function") or {}
        name = func.get("name")
        if not isinstance(name, str) or not name:
            continue
        out.append({
            "name": name,
            "description": str(func.get("description") or ""),
            "input_schema": func.get("parameters") or {"type": "object", "properties": {}},
        })
    return out


def _call_id(step: int, index: int) -> str:
    """El id que empareja una llamada con su resultado.

    Ollama no los lleva y Claude los exige, asi que se fabrican por posicion.
    Deterministas a proposito: la misma conversacion da los mismos ids, y por
    tanto los mismos bytes, y por tanto acierta la cache.
    """
    return f"alpha_{step}_{index}"


def talk_for_claude(messages) -> tuple[str, list]:
    """La conversacion de ALPHA, en el formato de Claude.

    Devuelve (sistema, mensajes). Claude lleva el sistema en su propio campo,
    no como un turno mas.

    Tres cosas que Claude exige y Ollama no:
      - el primer turno tiene que ser del usuario;
      - cada `tool_result` lleva el id de su `tool_use`;
      - los resultados de una misma tanda van en UN SOLO mensaje. Repartirlos
        en varios le ensena al modelo a dejar de pedir cosas en paralelo.
    """
    system, out, step = "", [], 0
    pending: list = []          # ids de la tanda de llamadas que falta contestar
    results: list = []          # los resultados de esa tanda, aun sin enviar

    def flush():
        """Soltar la tanda de resultados acumulada, como un solo mensaje."""
        nonlocal results
        if results:
            out.append({"role": "user", "content": results})
            results = []

    for message in messages or ():
        role = (message or {}).get("role")
        content = message.get("content")
        if role == "system":
            # Varios se juntan; ALPHA manda uno, pero no cuesta nada admitir mas.
            system = (system + "\n" + str(content or "")).strip() if system else str(content or "")
            continue
        if role == "tool":
            # Un resultado. Va contra el id que toque de la tanda abierta.
            got = pending.pop(0) if pending else _call_id(step, 0)
            results.append({"type": "tool_result", "tool_use_id": got,
                            "content": str(content or "")})
            continue
        flush()
        if role == "assistant":
            calls = message.get("tool_calls") or ()
            if not calls:
                out.append({"role": "assistant", "content": str(content or "")})
                continue
            step += 1
            blocks, pending = [], []
            text = str(content or "").strip()
            if text:
                blocks.append({"type": "text", "text": text})
            for index, call in enumerate(calls):
                func = (call or {}).get("function") or {}
                got = _call_id(step, index)
                pending.append(got)
                blocks.append({"type": "tool_use", "id": got,
                               "name": str(func.get("name") or ""),
                               "input": func.get("arguments") or {}})
            out.append({"role": "assistant", "content": blocks})
            continue
        out.append({"role": "user", "content": str(content or "")})
    flush()
    # Claude rechaza una conversacion que no empiece por el usuario. Pasa si lo
    # hablado se recorta justo por un turno de ALPHA.
    while out and out[0]["role"] != "user":
        out.pop(0)
    return system, out


def said_by_claude(blocks) -> tuple[str, list]:
    """Lo que contesto Claude, en el formato que ALPHA ya sabe leer.

    Devuelve (texto, [(nombre, argumentos)]). Igual que run_tools en local: son
    las herramientas que el modelo QUIERE usar, no las que se han usado.
    """
    text, asked = [], []
    for block in blocks or ():
        kind = getattr(block, "type", None) or (block or {}).get("type")
        if kind == "text":
            got = getattr(block, "text", None) or (block or {}).get("text") or ""
            if got:
                text.append(got)
        elif kind == "tool_use":
            name = getattr(block, "name", None) or (block or {}).get("name")
            args = getattr(block, "input", None)
            if args is None:
                args = (block or {}).get("input")
            if isinstance(name, str) and isinstance(args, dict):
                asked.append((name, args))
    return "\n".join(text).strip(), asked


def spent(usage, model: str) -> dict:
    """Lo que costo una vuelta, en dolares y en tokens.

    Se lee por campos, no comparando objetos enteros: la API anade campos.
    """
    def num(name):
        got = getattr(usage, name, None)
        if got is None and isinstance(usage, dict):
            got = usage.get(name)
        return int(got or 0)

    fresh = num("input_tokens")
    cached = num("cache_read_input_tokens")
    written = num("cache_creation_input_tokens")
    out = num("output_tokens")
    pin, pout, pcache = PRICES.get(model, PRICES[DEFAULT])
    cost = (fresh * pin + written * pin * 1.25 + cached * pcache + out * pout) / 1e6
    return {"in": fresh, "cached": cached, "written": written, "out": out,
            "usd": round(cost, 6), "model": model}


# ------------------------------------------------------------------ cliente

# El cliente se guarda entre llamadas: montarlo cada vez abre una conexion
# nueva y tira por tierra lo que se gana con la cache.
_CLIENT = None


def _client():
    global _CLIENT
    if _CLIENT is not None:
        return _CLIENT
    try:
        import anthropic
    except ImportError as exc:
        raise Problem("Falta el paquete de la nube. Ejecuta ACTIVAR_NUBE.cmd.",
                      "NO_SDK", 409) from exc
    _CLIENT = anthropic.Anthropic(api_key=_key(), max_retries=2)
    return _CLIENT


def forget_client() -> None:
    """Olvidar el cliente. Hace falta al cambiar o quitar la clave."""
    global _CLIENT
    _CLIENT = None


def _problem(exc):
    """Traducir el fallo del SDK a algo que se pueda leer y arreglar."""
    try:
        import anthropic
    except ImportError:
        return Problem(f"Fallo llamando a la nube: {exc}", "CLOUD_FAILED", 502)
    if isinstance(exc, anthropic.AuthenticationError):
        return Problem("La clave de la nube no vale. Ponla otra vez en Equipo.",
                       "KEY_BAD", 401)
    if isinstance(exc, anthropic.PermissionDeniedError):
        return Problem("Esa clave no tiene permiso para este modelo.", "KEY_SCOPE", 403)
    if isinstance(exc, anthropic.NotFoundError):
        return Problem("Ese modelo no existe o no esta disponible para tu cuenta.",
                       "MODEL_GONE", 404)
    if isinstance(exc, anthropic.RateLimitError):
        return Problem("La nube va saturada. Prueba en un momento.", "CLOUD_BUSY", 429)
    if isinstance(exc, anthropic.APIConnectionError):
        return Problem("No hay conexion con la nube. Comprueba internet, o usa "
                       "el modelo de tu PC en Equipo.", "NO_NET", 503)
    if isinstance(exc, anthropic.APIStatusError):
        if getattr(exc, "status_code", 0) >= 500:
            return Problem("La nube ha fallado por su lado. Prueba otra vez.",
                           "CLOUD_DOWN", 502)
        return Problem(f"La nube ha rechazado la peticion: {exc}", "CLOUD_REFUSED", 502)
    return Problem(f"Fallo llamando a la nube: {exc}", "CLOUD_FAILED", 502)


def _send(model, system, messages, tools, room, effort):
    """Una llamada. Todo lo comun vive aqui: cache, respaldo y contabilidad."""
    if model not in PRICES:
        raise Problem("Ese modelo de nube no esta en la lista de ALPHA.",
                      "MODEL_UNKNOWN", 400)
    start = time.monotonic()
    body = {
        "model": model,
        "max_tokens": room,
        "messages": messages,
        "output_config": {"effort": effort},
        # El sistema y las herramientas son identicos en cada vuelta, asi que se
        # cachean: es de donde sale casi todo el ahorro. El breakpoint va en lo
        # ultimo estable; lo que cambia (la conversacion) queda despues.
        "system": [{"type": "text", "text": system,
                    "cache_control": {"type": "ephemeral"}}] if system else None,
        # Si un clasificador declina la peticion, se reintenta sola en otro
        # modelo en vez de quedarse sin contestar.
        "betas": ["server-side-fallback-2026-07-01"],
        "fallbacks": "default",
    }
    if tools:
        body["tools"] = tools
    body = {k: v for k, v in body.items() if v is not None}
    try:
        with _client().beta.messages.stream(**body) as flow:
            answer = flow.get_final_message()
    except Problem:
        raise
    except Exception as exc:                      # el SDK tiene muchas clases
        raise _problem(exc) from exc
    LAST.clear()
    LAST.update(spent(getattr(answer, "usage", None), model),
                seconds=round(time.monotonic() - start, 1),
                stop=getattr(answer, "stop_reason", ""))
    if getattr(answer, "stop_reason", "") == "refusal":
        raise Problem("Claude ha declinado contestar a eso.", "REFUSED", 422)
    return answer, round(time.monotonic() - start, 1)


def run_tools(model, messages, tools, tokens=ROOM_TOOLS):
    """Una vuelta del bucle de agente, contra la nube.

    Misma forma que la de local: (texto, llamadas, segundos).
    """
    system, talk = talk_for_claude(messages)
    answer, seconds = _send(model, system, talk, tools_for_claude(tools),
                            max(tokens, ROOM_TOOLS), EFFORT_TOOLS)
    text, asked = said_by_claude(getattr(answer, "content", None))
    return text, asked, seconds


def run_model(model, system, prompt, tokens=ROOM_TALK):
    """Una pregunta suelta, contra la nube. Misma forma que la de local."""
    answer, seconds = _send(model, str(system or ""),
                            [{"role": "user", "content": str(prompt)}], None,
                            max(tokens, ROOM_TALK), EFFORT_TALK)
    text, _ = said_by_claude(getattr(answer, "content", None))
    if not text:
        raise Problem("La nube ha contestado en blanco. Prueba a preguntarlo "
                      "de otra forma.", "CLOUD_EMPTY", 502)
    return text, seconds
