"""Abrir lo que ya esta en el PC: un programa, una carpeta, una pagina.
La regla que manda aqui: ALPHA no ejecuta lo que le dices. Solo abre cosas que
Windows YA ofrece —un acceso directo del menu inicio, una carpeta que existe,
una direccion web— y que se han encontrado antes de oir la frase. Una orden mal
transcrita puede no encontrar nada; no puede inventarse un comando.
"""
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import sys
import unicodedata

from .contracts import Problem
# Carpetas del menu inicio, donde Windows guarda los accesos directos de todo lo
# instalado. Son las dos que existen en cualquier Windows.
MENUS = (
    r"%ProgramData%\Microsoft\Windows\Start Menu\Programs",
    r"%APPDATA%\Microsoft\Windows\Start Menu\Programs",
)
# Cuantos accesos directos se indexan como mucho. Un menu inicio normal tiene
# unos cientos; el tope evita que un PC raro deje a ALPHA pensando.
MOST = 2000
SAFE_SCHEMES = ("https://", "http://")
@dataclass(frozen=True)
class Thing:
    """Algo que se puede abrir, encontrado antes de oir ninguna frase."""
    name: str
    kind: str      # "programa" | "carpeta" | "web"
    target: str
def flat(text: str) -> str:
    """Sin tildes y en minusculas, para comparar lo oido con lo instalado."""
    pure = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in pure if unicodedata.category(c) != "Mn")
def installed() -> list[Thing]:
    """Los programas del menu inicio. Fuera de Windows, ninguno."""
    out, seen = [], set()
    for raw in MENUS:
        folder = Path(os.path.expandvars(raw))
        if raw == os.path.expandvars(raw) or not folder.is_dir():
            continue
        for link in sorted(folder.rglob("*.lnk")):
            key = flat(link.stem)
            if key in seen or len(out) >= MOST:
                continue
            seen.add(key)
            out.append(Thing(link.stem, "programa", str(link)))
    return out
def web(said: str) -> Thing | None:
    """Una direccion web, solo si lo parece. Nada de adivinar dominios."""
    word = said.strip().split()[0] if said.strip() else ""
    low = word.lower()
    if low.startswith(SAFE_SCHEMES):
        return Thing(word, "web", word)
    # «youtube.com», «www.aemet.es/prevision»: un punto, sin espacios y con un
    # final de dominio de verdad. La ruta, si la hay, no se mira.
    if " " in word or "." not in low:
        return None
    host = low.split("/", 1)[0]
    if host.endswith(".") or len(host) <= 4:
        return None
    tail = host.rsplit(".", 1)[-1]
    if tail.isalpha() and 2 <= len(tail) <= 6:
        return Thing(word, "web", "https://" + word)
    return None
def pick(said: str, things: list[Thing]) -> Thing | None:
    """Cual de las cosas encontradas es la que dijo.
    Primero la que se llama igual, luego la que empieza igual, luego la que lo
    contiene. Si dos empatan en la ultima, ninguna: abrir el programa
    equivocado es peor que decir que no se encontro.
    """
    want = flat(said).strip()
    if not want:
        return None
    exact = [t for t in things if flat(t.name) == want]
    if exact:
        return exact[0]
    # Un trozo muy corto coincide con cualquier cosa: «re» no es una orden.
    # Un nombre entero si vale, aunque sea corto.
    if len(want) < 3:
        return None
    starts = [t for t in things if flat(t.name).startswith(want)]
    if len(starts) == 1:
        return starts[0]
    if starts:
        return min(starts, key=lambda t: len(t.name))
    inside = [t for t in things if want in flat(t.name)]
    return inside[0] if len(inside) == 1 else None
def open_thing(thing: Thing) -> None:
    """Abrir, con lo que el sistema use para ello. Nunca una shell.

    Que el sistema no pueda abrirlo es un caso corriente —un acceso directo que
    apunta a un programa desinstalado, una carpeta en un disco desconectado— y
    se cuenta como tal, no como un fallo de ALPHA.
    """
    try:
        if sys.platform == "win32":
            os.startfile(thing.target)  # noqa: S606  - es la forma de Windows
            return
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([opener, thing.target],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        raise Problem(f"Windows no ha podido abrir {thing.name}.",
                      "OPEN_FAILED", 502) from exc


def openable(projects, scope: str = "any") -> list[Thing]:
    """Todo lo que ALPHA puede abrir ahora mismo, buscado antes de oir nada.

    Las carpetas de los proyectos van primero: «abre Torre Norte» es la carpeta
    del proyecto, no un programa que se llame parecido.
    """
    out = [Thing(row["name"], "carpeta", row["folder"]) for row in projects.folders()]
    if scope == "folder":
        return out
    return out if scope == "web" else out + installed()


def resolve(said: str, projects, scope: str = "any") -> Thing:
    """Que abrir, o por que no se puede. Nunca ejecuta lo que se le dice."""
    said = " ".join(str(said or "").split())
    if not said:
        raise Problem("No he entendido qué abrir.", "OPEN_EMPTY", 400)
    if scope != "folder":
        page = web(said)
        if page is not None:
            return page
    found = pick(said, openable(projects, scope))
    if found is None:
        if scope == "web":
            raise Problem("Para abrir una página dime su dirección, como «abre aemet.es».",
                          "OPEN_NOT_FOUND", 404)
        raise Problem(f"No encuentro «{said}» en este PC.", "OPEN_NOT_FOUND", 404)
    return found
