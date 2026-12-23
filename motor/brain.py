"""Quien piensa: la nube o tu PC. ALPHA no se queda muda por quedarse sin red.

El oido y la voz NO pasan por aqui: viven en tu PC pase lo que pase. Lo unico
que puede salir es el texto ya transcrito de lo que preguntas.

La regla del respaldo, que es la que hace que esto se pueda usar a diario: si
la nube no contesta por algo de fuera -sin internet, sin clave, saturada- ALPHA
cae al modelo de tu PC y TE LO DICE. Si la nube rechaza la peticion por como
esta hecha, no cae: eso es un fallo mio y taparlo con el modelo local lo
esconderia hasta que alguien mirase la factura.
"""
from __future__ import annotations

from . import cloud, local
from .contracts import Problem

# Fallos de fuera: se cae al PC y se avisa.
OUTSIDE = ("NO_NET", "NO_KEY", "NO_SDK", "CLOUD_BUSY", "CLOUD_DOWN", "KEY_BAD",
           "KEY_SCOPE", "MODEL_GONE")

# Lo ultimo que paso: donde penso y si hubo que caer al PC.
LAST: dict = {"where": "", "fell": "", "usd": 0.0}


def here() -> list:
    """Los modelos descargados en el PC, o ninguno si Ollama no esta abierto.

    Con el cerebro en la nube, no tener Ollama pasa a ser lo normal: no puede
    tumbar la tarjeta de Equipo ni el respaldo.
    """
    try:
        return list(local.available())
    except Problem:
        return []


def models() -> dict:
    """Lo que ALPHA puede usar para pensar, y en que estado esta cada cosa."""
    return {
        "cloud": list(cloud.CLOUD),
        "cloud_default": cloud.DEFAULT,
        "cloud_ready": cloud.key_here(),
        "local": list(local.MODELS),
        "local_here": here(),
    }


def is_cloud(model) -> bool:
    return str(model) in cloud.PRICES


def _fallback(model):
    """A que modelo del PC se cae. El primero que este descargado."""
    got = here()
    for name in local.MODELS:
        if name in got:
            return name
    return None


def _note(where, fell="", usd=0.0):
    LAST.clear()
    LAST.update(where=where, fell=fell, usd=usd)


def _with_fallback(model, run_cloud, run_local):
    """Intentar la nube; caer al PC solo si el fallo viene de fuera."""
    try:
        got = run_cloud()
    except Problem as exc:
        if exc.code not in OUTSIDE:
            _note("nube")
            raise
        spare = _fallback(model)
        if spare is None:
            _note("nube")
            raise
        got = run_local(spare)
        _note("pc", fell=str(exc))
        return got
    _note("nube", usd=cloud.LAST.get("usd", 0.0))
    return got


def run_tools(model, messages, tools, tokens=700):
    """Una vuelta del bucle de agente, piense donde piense. Misma forma."""
    if not is_cloud(model):
        _note("pc")
        return local.run_tools(model, messages, tools, tokens)
    return _with_fallback(
        model,
        lambda: cloud.run_tools(model, messages, tools),
        lambda spare: local.run_tools(spare, messages, tools, tokens))


def run_model(model, system, prompt, tokens=950):
    """Una pregunta suelta, piense donde piense. Misma forma."""
    if not is_cloud(model):
        _note("pc")
        return local.run_model(model, system, prompt, tokens)
    return _with_fallback(
        model,
        lambda: cloud.run_model(model, system, prompt),
        lambda spare: local.run_model(spare, system, prompt, tokens))


def brain_state() -> dict:
    """Como esta el cerebro, para la tarjeta de Equipo.

    Nunca lleva la clave dentro: solo si hay una.
    """
    state = models()
    state.update(last=dict(LAST), spent=dict(cloud.LAST))
    return state


def why_it_fell() -> str:
    """Por que ALPHA penso en el PC en vez de en la nube, si paso."""
    return LAST.get("fell", "")
