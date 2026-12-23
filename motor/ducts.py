"""Cálculo determinista sin acceso al disco, al modelo ni a la red."""
import math
import re

from .contracts import Problem


def number(v):
    raw = str(v).strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,8}(?:\.\d{1,4})?", raw) or float(raw) <= 0:
        raise Problem("Ingresa caudal y dimensiones mayores que cero, sin separador de miles.")
    return float(raw)


def area_of(width, height):
    """Sección libre en m², con las medidas en milímetros."""
    return number(width) * number(height) / 1_000_000


def round_area(diameter):
    d = number(diameter) / 1000
    return math.pi * d * d / 4


def speed_in(flow, area):
    """v = (Q / 3600) / A, con el caudal en m³/h."""
    return number(flow) / 3600 / area


def flow_in(speed, area):
    """Q = v · A · 3600. El caudal que cabe a esa velocidad."""
    return number(speed) * area * 3600


def section_for(flow, speed):
    """La sección que hace falta, y el lado cuadrado y el diámetro que la dan."""
    area = number(flow) / 3600 / number(speed)
    return {"area": area, "side": math.sqrt(area) * 1000,
            "diameter": math.sqrt(4 * area / math.pi) * 1000}


def equivalent(width, height):
    """Diámetro equivalente de un ducto rectangular (ASHRAE).

    De = 1,30 · (a·b)^0,625 / (a+b)^0,25, con todo en milímetros.
    """
    a, b = number(width), number(height)
    return 1.30 * (a * b) ** 0.625 / (a + b) ** 0.25


def velocity(values):
    if not isinstance(values, list) or len(values) != 3:
        raise Problem("Ejemplo de uso: /ducto 1395 300 300")
    q, w, h = map(number, values)
    area = w * h / 1_000_000
    v = q / 3600 / area
    answer = (f"Velocidad media   {v:.2f} m/s\nCaudal   {q:g} m³/h\nSección libre   {w:g} × {h:g} mm\n"
              f"Área   {area:.6f} m²\n\nv = (Q / 3600) / A").replace(".", ",")
    return {"value": v, "area": area, "text": answer}

