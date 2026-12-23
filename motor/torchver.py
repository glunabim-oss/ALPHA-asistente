"""Que PyTorch acaba de instalarse. Imprime "2.6.0 2.6.0".

Vive aparte porque va dentro de un `set /p` de batch, y una linea de Python con
comillas dentro de un `for /f` se parte en seco. Mismo truco que motor/cudnn.py.

Por que hace falta: chatterbox-tts fija la version de torch al dedillo
(torch==2.6.0 hoy). Si el instalador baja primero el torch mas nuevo del indice
de CUDA, pip lo tira despues para poner la version fijada desde PyPI, que en
Windows es la de procesador. Son gigas tirados y una voz lenta sin que nada lo
diga. Asi que primero se instala el motor, se mira que torch dejo puesto, y ESA
version se vuelve a traer del indice de CUDA.
"""

import sys


def installed():
    """Las versiones puestas, o cadenas vacias si no hay nada."""
    try:
        import importlib.metadata as data
    except ImportError:
        return "", ""
    out = []
    for name in ("torch", "torchaudio"):
        try:
            out.append(data.version(name))
        except Exception:
            out.append("")
    return out[0], out[1]


def main():
    torch, audio = installed()
    if not torch or not audio:
        return 1
    print(torch, audio)
    return 0


if __name__ == "__main__":
    sys.exit(main())
