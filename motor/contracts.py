"""Errores públicos. Los códigos son estables, los textos se pueden traducir."""
import re


class Problem(Exception):
    """Solo mensajes aptos para la interfaz. Nunca incluir excepciones externas."""

    def __init__(self, message: str, code: str = "INPUT_INVALID", status: int = 400):
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,47}", code):
            raise ValueError("Código de error no válido")
        self.code = code
        self.status = status
        super().__init__(message)
