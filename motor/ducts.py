"""Cálculo determinista sin acceso al disco, al modelo ni a la red."""
import re

from .contracts import Problem


def number(v):
    raw = str(v).strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,8}(?:\.\d{1,4})?", raw) or float(raw) <= 0:
        raise Problem("Ingresa caudal y dimensiones mayores que cero, sin separador de miles.")
    return float(raw)


def velocity(values):
    if not isinstance(values, list) or len(values) != 3:
        raise Problem("Ejemplo de uso: /ducto 1395 300 300")
    q, w, h = map(number, values)
    area = w * h / 1_000_000
    v = q / 3600 / area
    answer = (f"Velocidad media   {v:.2f} m/s\nCaudal   {q:g} m³/h\nSección libre   {w:g} × {h:g} mm\n"
              f"Área   {area:.6f} m²\n\nv = (Q / 3600) / A").replace(".", ",")
    return {"value": v, "area": area, "text": answer}

