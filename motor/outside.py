"""Lo unico de ALPHA que sale de tu PC. Apagado hasta que tu lo enciendas.

Todo lo demas vive aqui dentro: los apuntes, las actas, la voz, el modelo. Esto
no, y por eso va aparte y con un interruptor.

Lo que sale, cuando esta encendido:

    el tiempo     el nombre del sitio que preguntes, y nada mas
    wikipedia     el termino que preguntes, y nada mas

Lo que NO sale, nunca: tus apuntes, tus actas, tus pendientes, tus documentos,
el nombre de tus proyectos, tu nombre, tu correo. Las funciones de aqui reciben
una palabra y devuelven un dato; no tienen forma de leer tu base.

Tampoco se manda quien eres. La cabecera dice "ALPHA" y la version, como
cualquier programa, sin nada tuyo dentro.
"""

import json
import socket
import urllib.error
import urllib.parse
import urllib.request

from .contracts import Problem

CLIENT = "ALPHA/0.1 (asistente local)"
WAIT = 12                  # Segundos. Esto no puede colgar una conversacion.
MOST = 200_000             # Bytes. Una respuesta enorme no se lee entera.
PLACE_LIMIT = 60
TERM_LIMIT = 80

# El cielo, en palabras. Son los codigos WMO que devuelve Open-Meteo.
SKY = {
    0: "despejado", 1: "casi despejado", 2: "parcialmente nublado", 3: "nublado",
    45: "con niebla", 48: "con niebla helada",
    51: "con llovizna débil", 53: "con llovizna", 55: "con llovizna fuerte",
    56: "con llovizna helada", 57: "con llovizna helada fuerte",
    61: "con lluvia débil", 63: "lloviendo", 65: "con lluvia fuerte",
    66: "con lluvia helada", 67: "con lluvia helada fuerte",
    71: "con nieve débil", 73: "nevando", 75: "con nieve fuerte",
    77: "con granizo fino",
    80: "con chubascos", 81: "con chubascos", 82: "con chubascos fuertes",
    85: "con chubascos de nieve", 86: "con chubascos de nieve fuertes",
    95: "con tormenta", 96: "con tormenta y granizo", 99: "con tormenta y granizo",
}


def fetch(url: str, params: dict):
    """Una peticion de solo lectura. Devuelve JSON o explica por que no."""
    full = url + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(full, headers={
        "User-Agent": CLIENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=WAIT) as answer:
            raw = answer.read(MOST)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise Problem("El servicio ha pedido esperar. Prueba en un minuto.",
                          "OUTSIDE_BUSY", 503) from exc
        raise Problem("El servicio no ha contestado bien.", "OUTSIDE_HTTP", 502) from exc
    except (urllib.error.URLError, socket.timeout, OSError) as exc:
        raise Problem("No hay conexión, o el servicio no responde.",
                      "OUTSIDE_DOWN", 503) from exc
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise Problem("El servicio ha contestado algo ilegible.",
                      "OUTSIDE_GIBBERISH", 502) from exc


def weather(place: str):
    """El tiempo en un sitio. Lo unico que sale de aqui es el nombre del sitio."""
    place = " ".join(str(place or "").split())[:PLACE_LIMIT]
    if len(place) < 2:
        raise Problem("Dime de qué sitio.", "OUTSIDE_ARGS", 400)
    found = fetch("https://geocoding-api.open-meteo.com/v1/search",
                  {"name": place, "count": 1, "language": "es", "format": "json"})
    hits = found.get("results") or []
    if not hits:
        raise Problem("No encuentro ese sitio en el mapa.", "PLACE_UNKNOWN", 404)
    spot = hits[0]
    sky = fetch("https://api.open-meteo.com/v1/forecast", {
        "latitude": spot["latitude"], "longitude": spot["longitude"],
        "current": "temperature_2m,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto", "forecast_days": 2})
    now = sky.get("current") or {}
    days = sky.get("daily") or {}
    return {
        "place": spot.get("name", place),
        "region": spot.get("admin1") or spot.get("country") or "",
        "degrees": now.get("temperature_2m"),
        "sky": SKY.get(now.get("weather_code"), "sin datos del cielo"),
        "wind": now.get("wind_speed_10m"),
        "high": (days.get("temperature_2m_max") or [None])[0],
        "low": (days.get("temperature_2m_min") or [None])[0],
        "rain": (days.get("precipitation_probability_max") or [None])[0],
        "tomorrow_high": (days.get("temperature_2m_max") or [None, None])[1],
        "tomorrow_rain": (days.get("precipitation_probability_max") or [None, None])[1],
    }


def spoken_weather(out: dict):
    """El tiempo dicho como lo diria una persona, no como una tabla."""
    where = out["place"] + (", " + out["region"] if out["region"] else "")
    parts = [f'En {where} hay {round(out["degrees"])} grados, {out["sky"]}.'
             if out["degrees"] is not None else f"No tengo la temperatura de {where}."]
    if out["high"] is not None and out["low"] is not None:
        parts.append(f'Hoy entre {round(out["low"])} y {round(out["high"])}.')
    if out["rain"]:
        parts.append(f'Probabilidad de lluvia, {out["rain"]}%.')
    if out["wind"]:
        parts.append(f'Viento de {round(out["wind"])} kilómetros por hora.')
    return " ".join(parts)


def wiki(term: str):
    """El resumen de Wikipedia en español. Sale el termino, y nada mas."""
    term = " ".join(str(term or "").split())[:TERM_LIMIT]
    if len(term) < 2:
        raise Problem("Dime qué busco.", "OUTSIDE_ARGS", 400)
    found = fetch("https://es.wikipedia.org/w/api.php", {
        "action": "query", "format": "json", "formatversion": 2,
        "prop": "extracts", "exintro": 1, "explaintext": 1, "redirects": 1,
        "generator": "search", "gsrsearch": term, "gsrlimit": 1})
    pages = ((found.get("query") or {}).get("pages") or [])
    if not pages:
        raise Problem("Wikipedia no tiene nada sobre eso.", "WIKI_EMPTY", 404)
    page = pages[0]
    text = " ".join((page.get("extract") or "").split())
    if not text:
        raise Problem("Wikipedia no tiene nada sobre eso.", "WIKI_EMPTY", 404)
    return {"title": page.get("title", term), "text": text[:1200],
            "link": "https://es.wikipedia.org/wiki/"
                    + urllib.parse.quote(page.get("title", term).replace(" ", "_"))}
