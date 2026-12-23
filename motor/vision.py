"""Mirar la pantalla: la captura y el modelo de vista, encadenados.

Vive aparte porque es lo unico de ALPHA que junta una captura con un modelo, y
porque lo usan dos caminos: la orden hablada y el bucle de agente. Duplicarlo
seria tener dos versiones de la misma regla.

La imagen no sale de este PC. Va a Ollama, en 127.0.0.1, igual que todo lo demas
que ALPHA le pregunta.
"""

from pathlib import Path

from .local import look_at

# Lo que se le pregunta cuando no dices que mirar.
DESCRIBE = ("Describe en español, en pocas frases, qué se ve en esta captura de "
            "pantalla: qué programa está abierto y qué hay en él. No inventes "
            "nada que no se vea.")


def shots_folder(projects, pid):
    """Donde van las capturas: con la obra si el proyecto tiene carpeta."""
    folder = (projects.open(pid)["project"].get("folder") or "").strip()
    return (Path(folder) / "Capturas ALPHA" if folder
            else projects.path.parent / "capturas")


def question(asked: str) -> str:
    """La pregunta que llega al modelo, limpia.

    «Mira la pantalla Y dime qué error pone»: la «y» sobra. Y aunque la pregunta
    sea del usuario, el modelo contesta en español y sin inventar, porque un
    modelo de vista rellena huecos con lo que parece.
    """
    asked = " ".join(str(asked or "").split())
    for start in ("y ", "e ", "a ver "):
        if asked.lower().startswith(start):
            asked = asked[len(start):].strip()
    if not asked:
        return DESCRIBE
    return ("Mira esta captura de pantalla y responde en español, sin inventar "
            "nada que no se vea: " + asked)


def see(shot: Path, asked: str = ""):
    """Lo que hay en una captura que ya esta en el disco.

    La captura se queda donde esta: la pidio el usuario y vale por si sola,
    aunque el modelo falle.
    """
    seen, took = look_at(Path(shot).read_bytes(), question(asked))
    return {"seen": seen, "shot": str(shot), "seconds": took}
