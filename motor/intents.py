"""Qué pidió la persona. Reglas cerradas y deterministas: aquí no entra el modelo.

Una frase mal oída no debe poder ejecutar nada raro, así que la decisión de qué
hacer no se delega en el modelo. Esta lista es fija, se lee entera y se prueba.
"""
from dataclasses import dataclass
import re
import unicodedata

# Abrir algo del PC. Va con «abre», que tambien empieza las ordenes de proyecto,
# asi que se mira despues de ellas: «abre el proyecto Torre Norte» no es un programa.
OPEN_MARKS = ("abre la carpeta de", "abre la carpeta del", "abre la carpeta",
              "abreme la carpeta de", "abreme la carpeta", "abre la pagina de",
              "abre la pagina", "abre la web de", "abre la web", "pon",
              "abreme", "abre", "arranca", "ejecuta", "lanza", "inicia")
# Lo que sigue a la marca y no nombra nada: «abre eso» no es una orden.
VAGUE = ("eso", "aquello", "esto", "lo", "la", "el", "ahi", "alli", "una cosa")
NOTE_MARKS = ("guarda una nota", "agrega una nota", "nueva nota", "toma nota", "apunta", "anota")
PROJECT_MARKS = ("abre el proyecto", "abreme el proyecto", "cambia al proyecto",
                 "pasa al proyecto", "abrir el proyecto", "cambiar al proyecto",
                 "abre proyecto", "cambia a", "abre")
# Órdenes que no se aceptan dictadas: una palabra mal oída no puede borrar ni cerrar.
SEARCH_MARKS = ("que apunte de", "que apunte sobre", "que apunte del", "que dije de",
                "que dije sobre", "que tengo de", "que tengo sobre", "que se de",
                "que sabes de", "que sabes sobre", "busca sobre", "busca de", "buscame",
                "busca", "que hay de", "que hay sobre", "recuerdas de", "recuerdas sobre")
REMIND_MARKS = ("recuerdame", "recuerdeme", "recordarme", "recuerda que tengo que",
                "apunta pendiente", "anota pendiente", "nuevo pendiente", "pendiente nuevo",
                "agrega un pendiente", "añade un pendiente", "anade un pendiente",
                "apunta un pendiente", "tengo que acordarme de")
# Lo pendiente de todos los proyectos. Va antes que PENDING_MARKS, porque «todo lo que
# tengo pendiente» contiene «que tengo pendiente» y si no se miraría solo este proyecto.
AGENDA_MARKS = (("today", ("que tengo para hoy", "que hay para hoy", "que tengo hoy",
                           "que hay hoy", "que toca hoy", "para hoy", "agenda de hoy",
                           "que tengo que hacer hoy")),
                ("week", ("que tengo esta semana", "que hay esta semana", "para esta semana",
                          "que queda esta semana", "esta semana que tengo")),
                ("all", ("todo lo que tengo pendiente", "todos los pendientes",
                         "todos mis pendientes", "en todos los proyectos",
                         "de todos los proyectos", "pendientes de todo")))
# Mandar en el PC. Cada entrada es lo que se dice y lo que hace: aqui no se
# interpreta nada, se compara. Lo mas largo primero, para que "baja el volumen"
# no lo atrape "baja".
PC_ORDERS = (
    ("sube el volumen", "volume_up"), ("sube la musica", "volume_up"),
    ("mas volumen", "volume_up"), ("sube el sonido", "volume_up"),
    ("baja el volumen", "volume_down"), ("baja la musica", "volume_down"),
    ("menos volumen", "volume_down"), ("baja el sonido", "volume_down"),
    ("quita el sonido", "volume_mute"), ("silencia el sonido", "volume_mute"),
    ("silencia la musica", "volume_mute"), ("mutea", "volume_mute"),
    ("siguiente cancion", "next_track"), ("pasa de cancion", "next_track"),
    ("siguiente tema", "next_track"), ("pon la siguiente", "next_track"),
    ("cancion anterior", "previous_track"), ("tema anterior", "previous_track"),
    ("vuelve a la anterior", "previous_track"),
    ("para la musica", "stop_media"),
    ("pausa la musica", "play_pause"), ("pausa el video", "play_pause"),
    ("reanuda la musica", "play_pause"), ("dale al play", "play_pause"),
    ("pausa", "play_pause"),
)
BIG_ORDERS = (
    ("bloquea el pc", "lock"), ("bloquea el ordenador", "lock"),
    ("bloquea la sesion", "lock"), ("bloquea el equipo", "lock"),
)
# Lo que se le pregunta a la pantalla cuando no dices que mirar.
SCREEN_ASK = ("Describe en español, en pocas frases, qué se ve en esta captura "
              "de pantalla: qué programa está abierto y qué hay en él. No "
              "inventes nada que no se vea.")
SCREEN_MARKS = ("que hay en mi pantalla", "que ves en mi pantalla",
                "que hay en la pantalla", "que ves en la pantalla",
                "mira mi pantalla", "mira la pantalla", "que estoy viendo",
                "que ves", "mira esto")

SHOT_MARKS = ("haz una captura", "captura de pantalla", "haz una foto de la pantalla",
              "pantallazo", "captura la pantalla")
# Lo que puede ir detras de una orden del PC sin cambiarla. Sin esto, «sube el
# volumen DEL VEX-03» se tomaba por subir el sonido, y en climatizacion el
# volumen es caudal de aire: una orden del PC tiene que ser la frase entera.
POLITE = ("", "por favor", "porfa", "ya", "anda", "gracias", "un poco", "algo",
          "un momento", "otra vez", "mas", "un poquito", "venga")


def whole_order(joined, orders):
    """Cual de estas ordenes ES la frase, no cual aparece dentro de ella."""
    for said, what in sorted(orders, key=lambda pair: -len(pair[0])):
        if joined == said or joined.startswith(said + " "):
            if joined[len(said):].strip() in POLITE:
                return what
    return None

# El tiempo y Wikipedia. Lo unico que sale del PC, y solo si esta encendido.
WEATHER_MARKS = ("que tiempo hace en", "que tiempo va a hacer en",
                 "el tiempo en", "tiempo en", "que tiempo hace", "que tiempo va a hacer",
                 "va a llover en", "va a llover", "que temperatura hace en",
                 "que temperatura hace", "el tiempo")
# Lo que nombra el sitio va primero: "busca en wikipedia X" no es buscar en lo
# tuyo, aunque empiece por "busca".
NAMED_WIKI = ("busca en wikipedia", "mira en wikipedia", "buscalo en wikipedia",
              "busca en internet", "buscalo en internet", "mira en internet")
WIKI_MARKS = NAMED_WIKI + ("que es un", "que es una", "que es el", "que es la",
                           "que es", "quien fue", "quien es")
# Palabras que son cuando, no donde. Sin esto "va a llover manana" tomaba
# "manana" por una ciudad y la buscaba en el mapa. Se comparan sueltas y todas:
# si lo que queda son SOLO estas, dijo cuando y no donde. Ninguna ciudad se
# llama entera con estas palabras.
WHEN_WORDS = frozenset((
    "hoy", "manana", "pasado", "tarde", "noche", "madrugada", "mediodia",
    "ahora", "mismo", "luego", "despues", "semana", "finde", "fin", "rato",
    "lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo",
    "este", "esta", "el", "la", "los", "las", "por", "de", "del", "proximo",
    "proxima", "siguiente", "que", "viene",
))

PENDING_MARKS = ("que tengo pendiente", "que tengo que hacer", "que hay pendiente",
                 "que esta pendiente", "mis pendientes", "los pendientes",
                 "lista de pendientes", "que me falta", "que queda por hacer", "pendientes")
# Formas de decir que algo ya está. La lista es fija a propósito: lo que no esté aquí
# se responde hablando, que no rompe nada, en vez de adivinar con el verbo.
FINISH_MARKS = ("ya hice", "ya esta hecho", "ya hecho", "marca como hecho", "dalo por hecho",
                "da por hecho", "ya termine", "ya terminamos", "ya hicimos", "ya lo hice",
                "ya la hice", "ya llame", "ya envie", "ya mande", "ya pague", "ya revise",
                "ya hable con", "ya quedo", "ya esta listo", "ya lo termine")
GUARDED = ("borra", "borrar", "borres", "elimina", "eliminar", "limpia", "cierra", "cerrar",
           "cierrate", "apaga", "apagate", "apagar")
FILLER = re.compile(r"^[\s:,.-]*(?:que\b|lo siguiente\b|esto\b|esta\b)?[\s:,.-]*", re.IGNORECASE)


@dataclass(frozen=True)
class Intent:
    kind: str
    values: tuple = ()
    text: str = ""
    scope: str = ""


def normalize(heard: str):
    """Texto sin tildes ni signos, y de dónde salió cada letra del original.

    El mapa permite recortar la nota sobre el texto tal cual se dijo, de modo que
    «VEX-03» siga siendo «VEX-03» y no «vex 03».
    """
    flat, source = [], []
    for position, letter in enumerate(heard.lower()):
        for piece in unicodedata.normalize("NFD", letter):
            if unicodedata.category(piece) == "Mn":
                continue
            flat.append(piece if (piece.isalnum() or piece in " ,.") else " ")
            source.append(position)
    return "".join(flat), source


def tokens(flat: str) -> list[str]:
    """Las palabras de la frase, sin signos. Una cifra dictada queda entera."""
    return re.findall(r"\d+[.,]\d+|\d+|[a-zñ]+", flat)


def tail(heard: str, flat: str, source: list[int], marks: tuple) -> str:
    """Lo dicho después de la orden, recortado del texto original y sin muletillas."""
    best = None
    for mark in marks:
        found = re.search(r"(?:^|\s)" + re.escape(mark) + r"(?=\s|$)", flat)
        # La marca más temprana, y entre las que empiezan igual, la más larga:
        # «abre el proyecto X» no puede quedarse en «abre» y devolver el resto entero.
        if found and (best is None or (found.start(), -found.end()) < best[0]):
            best = ((found.start(), -found.end()), found.end())
    if best is None or best[1] >= len(source):
        return ""
    rest = heard[source[best[1]]:]
    return FILLER.sub("", rest, count=1).strip(" ,.:;-")


# Los grupos de la ayuda, y las palabras que despiertan cada uno. Viven aqui
# porque reconocerlos es cosa de esta capa; los textos que se contestan estan en
# actions.py, que importa de aqui. Al reves seria un ciclo de importaciones.
#
# Una prueba exige que los nombres de aqui y las respuestas de alli sean los
# mismos: si no, una frase podria entrar como ayuda y luego no tener que
# contestar.
HELP_GROUPS = (
    ("notas", ("nota", "notas", "apunte", "apuntes", "buscar", "busca",
               "reunion", "reuniones", "acta", "actas")),
    ("pendientes", ("pendiente", "pendientes", "recordar", "recuerdame",
                    "agenda", "aviso", "avisos", "fecha", "fechas")),
    ("escribir", ("escribir", "escribe", "redactar", "redacta", "correo",
                  "correos", "carta", "cartas")),
    ("equipo", ("equipo", "pc", "ordenador", "abrir", "abre", "programa",
                "programas", "volumen", "musica", "pantalla", "bloquear")),
    ("fuera", ("fuera", "internet", "tiempo", "wikipedia")),
)


def help_topic(said: str):
    """El grupo de la ayuda que nombra la frase, o None.

    Lo usan `read` -para decidir si una pregunta va sobre ALPHA- y `_help`
    -para contestarla-. Un solo criterio: con dos, una frase podria entrar como
    ayuda y luego no encontrar su grupo.
    """
    padded = " " + (said or "") + " "
    for name, marks in HELP_GROUPS:
        if any(" " + mark + " " in padded for mark in marks):
            return name
    return None


def read(heard: str):
    """La orden que se reconoce, o None si esto es conversación y no una orden."""
    flat, source = normalize(heard)
    words = tokens(flat)
    if not words:
        return None
    joined = " ".join(words)

    # Nombrar Wikipedia o internet va antes que nada: «busca en wikipedia X» no
    # es buscar en lo tuyo, por mucho que empiece por «busca».
    for mark in NAMED_WIKI:
        if joined.startswith(mark + " "):
            term = tail(heard, flat, source, NAMED_WIKI)
            if term:
                return Intent("wiki", text=term)

    # Preguntar por lo guardado va antes que todo lo demás: «recuérdame qué apunté
    # sobre el VEX» es una búsqueda, no un pendiente nuevo.
    if any(re.search(r"(?:^|\s)" + mark + r"(?=\s|$)", flat) for mark in SEARCH_MARKS):
        asked = tail(heard, flat, source, SEARCH_MARKS)
        if asked:
            return Intent("search", text=asked)

    for scope, marks in AGENDA_MARKS:
        if any(mark in joined for mark in marks):
            return Intent("agenda", text=scope)

    # Lo que queda por hacer, antes de «recuérdame»: «recuérdame qué tengo pendiente»
    # es una pregunta, no un pendiente que se llame «qué tengo pendiente».
    if any(mark in joined for mark in PENDING_MARKS):
        return Intent("pending")

    if any(re.search(r"(?:^|\s)" + mark + r"(?=\s|$)", flat) for mark in FINISH_MARKS):
        which = tail(heard, flat, source, FINISH_MARKS)
        return Intent("pending_done", text=which) if which else Intent("pending_which")

    if any(re.search(r"(?:^|\s)" + mark + r"(?=\s|$)", flat) for mark in REMIND_MARKS):
        what = tail(heard, flat, source, REMIND_MARKS)
        return Intent("remind", text=what) if what else Intent("remind_empty")

    # Guardar una nota: «apunta que hay que borrar el filtro» es una nota.
    if any(re.search(r"(?:^|\s)" + mark + r"(?=\s|$)", flat) for mark in NOTE_MARKS):
        note = tail(heard, flat, source, NOTE_MARKS)
        return Intent("note", text=note) if note else Intent("note_empty")

    if any(mark in joined for mark in ("que puedes hacer", "que sabes hacer", "que ordenes",
                                       "que te puedo pedir", "para que sirves", "ayuda")):
        return Intent("help", text=joined)

    # «Cuentame de los pendientes», «que haces con los correos»: el detalle de
    # un grupo de la ayuda.
    #
    # Hace falta la apertura Y que nombre un grupo. Con la apertura sola,
    # «explicame que es un VEX» se convertia en una pregunta sobre ALPHA en vez
    # de una explicacion: justo el bot basico que esto venia a quitar. Y
    # «explicame» se cayo de la lista: es la apertura mas normal del mundo para
    # preguntar por cualquier otra cosa.
    if any(joined.startswith(mark) for mark in
           ("cuentame de", "cuentame lo de", "hablame de", "que haces con",
            "que haces en", "detalle de")) and help_topic(joined):
        return Intent("help", text=joined)

    if any(word in ("repite", "repitelo", "repiteme", "repitemelo") for word in words) \
            or "otra vez" in joined:
        return Intent("repeat")

    if "notas" in words and any(word in words for word in
                                ("lee", "leeme", "leer", "dime", "dame", "cuales", "que", "mis",
                                 "repasa", "recuerdame")):
        return Intent("notes")

    # Mandar en el PC. Va antes que «abre» y que «proyecto» porque son frases
    # enteras y cerradas: «sube el volumen» no se parece a nada mas.
    # El tiempo. Va antes que el PC porque "el tiempo en Valencia" no es una
    # orden corta y no choca con nada.
    for mark in WEATHER_MARKS:
        if joined == mark or joined.startswith(mark + " "):
            where = tail(heard, flat, source, WEATHER_MARKS)
            said = tokens(normalize(where or "")[0])
            if said and all(word in WHEN_WORDS for word in said):
                where = ""          # Dijo cuándo, no dónde: vale el sitio guardado.
            return Intent("weather", text=where)
    for mark in WIKI_MARKS:
        if joined.startswith(mark + " "):
            term = tail(heard, flat, source, WIKI_MARKS)
            if term:
                return Intent("wiki", text=term)

    key = whole_order(joined, PC_ORDERS)
    if key:
        return Intent("pc", text=key)
    big = whole_order(joined, BIG_ORDERS)
    if big:
        return Intent("pc_big", text=big)
    if whole_order(joined, [(mark, "shot") for mark in SHOT_MARKS]):
        return Intent("shot")
    # Mirar la pantalla admite cola, porque la cola es la pregunta:
    # «mira la pantalla y dime qué error pone».
    for mark in SCREEN_MARKS:
        if joined == mark or joined.startswith(mark + " "):
            return Intent("see", text=tail(heard, flat, source, SCREEN_MARKS))

    if "proyecto" in words:
        if any(word in words for word in ("abre", "abreme", "cambia", "pasa", "abrir", "cambiar")):
            name = tail(heard, flat, source, PROJECT_MARKS)
            return Intent("project_open", text=name) if name else Intent("project_which")
        if any(word in words for word in ("cual", "cuales", "que", "donde", "estoy", "abierto")):
            return Intent("project_which")

    # Abrir algo del PC. Va aqui, despues del proyecto, porque «abre» empieza las
    # dos y «abre el proyecto Torre Norte» no es un programa que lanzar.
    if any(word in words for word in ("abre", "abreme", "abrir", "pon", "arranca",
                                      "ejecuta", "lanza", "inicia")):
        want = tail(heard, flat, source, OPEN_MARKS)
        # «arranca el AutoCAD» busca AutoCAD, no «el AutoCAD».
        for article in ("el ", "la ", "los ", "las ", "un ", "una ", "mi ", "mis "):
            if normalize(want or "")[0].startswith(article):
                want = want[len(article):].strip()
                break
        if want and normalize(want)[0].strip() not in VAGUE:
            kind = "folder" if "carpeta" in joined else (
                "web" if ("pagina" in joined or "web" in joined) else "any")
            return Intent("open", text=want, scope=kind)

    # Sólo si manda la frase: «borra» dentro de una nota ya quedó atrás.
    if any(word in GUARDED for word in words[:2]):
        return Intent("guarded")
    return None
