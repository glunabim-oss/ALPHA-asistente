"""Errores públicos y lo que viaja como archivo. Los códigos son estables."""
import re
from typing import NamedTuple


class File(NamedTuple):
    """Una descarga: los bytes y qué son.

    El servidor mandaba cualquier resultado en bytes como si fuera un Word, porque
    hasta ahora solo había uno. Decirlo aquí evita que el segundo llegue mal.
    """

    data: bytes
    mime: str


class Problem(Exception):
    """Solo mensajes aptos para la interfaz. Nunca incluir excepciones externas."""

    def __init__(self, message: str, code: str = "INPUT_INVALID", status: int = 400):
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,47}", code):
            raise ValueError("Código de error no válido")
        self.code = code
        self.status = status
        super().__init__(message)
