"""Persistencia de proyectos. Una conexión y transacción por operación."""
from contextlib import contextmanager, closing
from datetime import date, datetime
from pathlib import Path
import sqlite3
import tempfile

from .contracts import Problem
from .context import ABOUT_LIMIT, NAME_LIMIT
from .pending import (TEXT_LIMIT as PENDING_LIMIT, as_date, due, horizon,
                      spoken, told)
from .memory import said

TITLE_LIMIT = 80
NOTE_LIMIT = 2000
PAPER_NAME = 120
FOLDER_LIMIT = 260  # El tope de ruta de Windows.
PAPER_LIMIT = 200_000


class Projects:
    def __init__(self, root: Path):
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "alpha.sqlite"
        self._initialize()

    @contextmanager
    def connection(self):
        with closing(sqlite3.connect(self.path, timeout=8)) as con:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys=ON")
            with con:
                yield con

    def _initialize(self):
        with self.connection() as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS workspaces(
                id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                notes TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '',
                minutes TEXT NOT NULL DEFAULT '', revision INTEGER NOT NULL DEFAULT 0,
                folder TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS turns(
                id INTEGER PRIMARY KEY, project INTEGER REFERENCES workspaces(id) ON DELETE CASCADE,
                speaker TEXT NOT NULL, body TEXT NOT NULL, stamp TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS turns_project ON turns(project,id);
            CREATE TABLE IF NOT EXISTS pending(
                id INTEGER PRIMARY KEY,
                project INTEGER REFERENCES workspaces(id) ON DELETE CASCADE,
                text TEXT NOT NULL, due TEXT NOT NULL DEFAULT '',
                done TEXT NOT NULL DEFAULT '', created TEXT NOT NULL,
                rung TEXT NOT NULL DEFAULT '');
            CREATE INDEX IF NOT EXISTS pending_project ON pending(project,done);
            CREATE TABLE IF NOT EXISTS meetings(
                id INTEGER PRIMARY KEY,
                project INTEGER REFERENCES workspaces(id) ON DELETE CASCADE,
                title TEXT NOT NULL, source TEXT NOT NULL DEFAULT '',
                minutes TEXT NOT NULL DEFAULT '', held TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS meetings_project ON meetings(project,id);
            CREATE TABLE IF NOT EXISTS entries(
                id INTEGER PRIMARY KEY,
                project INTEGER REFERENCES workspaces(id) ON DELETE CASCADE,
                text TEXT NOT NULL, stamp TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS entries_project ON entries(project,id);
            CREATE TABLE IF NOT EXISTS papers(
                id INTEGER PRIMARY KEY,
                project INTEGER REFERENCES workspaces(id) ON DELETE CASCADE,
                name TEXT NOT NULL, body TEXT NOT NULL, added TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS papers_project ON papers(project,id);
            CREATE TABLE IF NOT EXISTS settings(
                key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
            INSERT OR IGNORE INTO workspaces(id, name) VALUES(1,'Personal');
            """)
            self._add_columns(con)

    # Columnas añadidas después de la primera versión. CREATE TABLE IF NOT EXISTS crea
    # tablas nuevas, pero no toca una que ya existe: sin esto, una base de una versión
    # anterior se queda sin la columna y ALPHA falla al abrirla.
    LATER = (("pending", "rung", "TEXT NOT NULL DEFAULT ''"),
             ("workspaces", "folder", "TEXT NOT NULL DEFAULT ''"))

    @classmethod
    def _add_columns(cls, con):
        for table, column, kind in cls.LATER:
            have = {row["name"] for row in con.execute(f"PRAGMA table_info({table})")}
            if column not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")

    @staticmethod
    def _project(con, pid):
        row = con.execute("SELECT * FROM workspaces WHERE id=?", (pid,)).fetchone()
        if not row:
            raise Problem("Proyecto no encontrado. Actualiza la ventana.", "PROJECT_MISSING", 404)
        return dict(row)

    @staticmethod
    def _history(con, pid):
        rows = con.execute(
            "SELECT speaker,body,stamp FROM (SELECT id,speaker,body,stamp FROM turns "
            "WHERE project=? ORDER BY id DESC LIMIT 80) ORDER BY id", (pid,))
        return [dict(row) for row in rows]

    def _workspace(self, con, pid):
        projects = con.execute("SELECT id,name FROM workspaces ORDER BY id")
        return {"projects": [dict(row) for row in projects], "project": self._project(con, pid),
                "history": self._history(con, pid), "pending": self._pending(con, pid),
                "meetings": self._meetings(con, pid), "papers": self._papers(con, pid),
                "entries": self._entries(con, pid)}

    def add_pending(self, pid, text, when=""):
        """Apunta algo por hacer. La fecha solo si se dijo: aquí no se adivina ninguna."""
        text = " ".join(str(text).split())
        if not 1 <= len(text) <= PENDING_LIMIT:
            raise Problem(f"Un pendiente cabe en {PENDING_LIMIT} caracteres.")
        # La fecha puede venir del cliente, así que aquí se comprueba que sea una fecha.
        # Guardar «mañana» como si lo fuera rompía después la agenda de todos los
        # proyectos, que la lee para ordenar.
        if when:
            try:
                as_date(when)
                if len(str(when)) > 10:
                    datetime.fromisoformat(when)
            except ValueError:
                raise Problem("Esa fecha no es una fecha.", "BAD_DATE") from None
        with self.connection() as con:
            self._project(con, pid)
            con.execute("INSERT INTO pending(project,text,due,created) VALUES(?,?,?,?)",
                        (pid, text, when, datetime.now().isoformat(timespec="seconds")))
            return {"pending": self._pending(con, pid)}

    def agenda(self, scope="today"):
        """Lo pendiente de TODOS los proyectos, que es como se pregunta «qué tengo hoy».

        Lo vencido entra siempre: haber pasado de fecha no lo quita de en medio.
        """
        until = horizon(scope)
        with self.connection() as con:
            rows = con.execute(
                "SELECT p.id,p.text,p.due,w.name AS project,w.id AS project_id "
                "FROM pending p JOIN workspaces w ON w.id=p.project "
                "WHERE p.done='' ORDER BY p.due='' , p.due, p.id")
            today = date.today()
            out = []
            for row in rows:
                item = dict(row)
                if until is not None and (not item["due"] or
                                          as_date(item["due"]) > until):
                    continue
                item["when"] = spoken(item["due"], today)
                item["late"] = bool(item["due"]) and item["when"].startswith("vencido")
                out.append(item)
        return {"agenda": out, "scope": scope}

    def pending(self, pid):
        with self.connection() as con:
            return {"pending": self._pending(con, pid)}

    @staticmethod
    def _pending(con, pid):
        """Lo que queda por hacer: primero lo que tiene fecha, y antes lo más próximo.

        La fecha va dicha como se habla y marcada si ya pasó, desde aquí, para que la
        pantalla y la voz no la interpreten cada una por su cuenta.
        """
        rows = con.execute(
            "SELECT id,text,due FROM pending WHERE project=? AND done='' "
            "ORDER BY due='' , due, id", (pid,))
        today = date.today()
        out = []
        for row in rows:
            item = dict(row)
            item["when"] = spoken(item["due"], today)
            item["late"] = bool(item["due"]) and item["when"].startswith("vencido")
            out.append(item)
        return out

    def add_paper(self, pid, name, body):
        """Guarda un documento ya leído. El texto llega leído, no el archivo."""
        name = " ".join(str(name).split())[:PAPER_NAME] or "documento"
        body = str(body).strip()[:PAPER_LIMIT]
        if not body:
            raise Problem("Ese documento no tiene texto que guardar.", "PAPER_EMPTY")
        with self.connection() as con:
            self._project(con, pid)
            con.execute("INSERT INTO papers(project,name,body,added) VALUES (?,?,?,?)",
                        (pid, name, body, datetime.now().isoformat(timespec="seconds")))
            return self._workspace(con, pid)

    def drop_paper(self, pid, which):
        with self.connection() as con:
            self._project(con, pid)
            changed = con.execute("DELETE FROM papers WHERE id=? AND project=?", (which, pid))
            if not changed.rowcount:
                raise Problem("Ese documento ya no está.", "PAPER_GONE", 409)
            return self._workspace(con, pid)

    @staticmethod
    def _papers(con, pid):
        rows = con.execute("SELECT id,name,added,length(body) AS size FROM papers "
                           "WHERE project=? ORDER BY id DESC", (pid,))
        return [dict(row) | {"day": told(dict(row)["added"])} for row in rows]

    def ringing(self, now=None):
        """Lo que vence ahora mismo y todavía no se ha avisado.

        Un pendiente con hora no sirve de nada si hay que abrir ALPHA y mirarlo. Solo
        avisa una vez: se marca al avisar, así que recargar la ventana no lo repite.
        """
        now = now or datetime.now()
        with self.connection() as con:
            rows = con.execute(
                "SELECT p.id,p.text,p.due,w.name AS project,w.id AS project_id "
                "FROM pending p JOIN workspaces w ON w.id=p.project "
                "WHERE p.done='' AND p.rung='' AND p.due!='' AND length(p.due)>10 "
                "ORDER BY p.due, p.id").fetchall()
            out = []
            for row in rows:
                if datetime.fromisoformat(row["due"]) <= now:
                    item = dict(row)
                    item["when"] = spoken(row["due"], now.date())
                    out.append(item)
            return out

    def rung(self, which, now=None):
        """Marca un aviso como dado. Lo dice quien avisó, no quien lo calculó."""
        now = now or datetime.now()
        with self.connection() as con:
            con.execute("UPDATE pending SET rung=? WHERE id=? AND rung=''",
                        (now.isoformat(timespec="seconds"), which))
            return {"rung": which}

    def fix_pending(self, pid, which, said):
        """Corrige un pendiente. La fecha se lee de lo escrito, como al dictarlo.

        Un pendiente dictado sale mal de vez en cuando, y hasta ahora la única salida
        era darlo por hecho sin estarlo.
        """
        when, text = due(said)
        text = " ".join(str(text).split())
        if not 1 <= len(text) <= PENDING_LIMIT:
            raise Problem(f"Un pendiente cabe en {PENDING_LIMIT} caracteres.")
        with self.connection() as con:
            self._project(con, pid)
            changed = con.execute(
                "UPDATE pending SET text=?,due=? WHERE id=? AND project=? AND done=''",
                (text, when.isoformat() if when else "", which, pid))
            if not changed.rowcount:
                raise Problem("Ese pendiente ya no está.", "PENDING_GONE", 409)
            return {"pending": self._pending(con, pid)}

    def drop_pending(self, pid, which):
        """Lo quita de en medio. No es lo mismo que darlo por hecho, y se nota al mirar."""
        with self.connection() as con:
            self._project(con, pid)
            changed = con.execute("DELETE FROM pending WHERE id=? AND project=?", (which, pid))
            if not changed.rowcount:
                raise Problem("Ese pendiente ya no está.", "PENDING_GONE", 409)
            return {"pending": self._pending(con, pid)}

    def drop_meeting(self, pid, which):
        with self.connection() as con:
            self._project(con, pid)
            changed = con.execute("DELETE FROM meetings WHERE id=? AND project=?", (which, pid))
            if not changed.rowcount:
                raise Problem("Esa reunión ya no está.", "MEETING_GONE", 409)
            return self._workspace(con, pid)

    def finish_pending(self, pid, which):
        """Lo da por hecho sin borrarlo, para que se pueda ver que estuvo ahí."""
        with self.connection() as con:
            row = con.execute("SELECT text FROM pending WHERE id=? AND project=? AND done=''",
                              (which, pid)).fetchone()
            if row is None:
                raise Problem("Ese pendiente ya no está.", "PENDING_GONE", 409)
            con.execute("UPDATE pending SET done=? WHERE id=?",
                        (datetime.now().isoformat(timespec="seconds"), which))
            return {"finished": row["text"], "pending": self._pending(con, pid)}

    def title(self, pid):
        """El nombre del proyecto abierto, sin cargar el resto del espacio de trabajo."""
        with self.connection() as con:
            return self._project(con, pid)["name"]

    def setting(self, key: str) -> str:
        """Un ajuste suelto de este PC. Vacío si no está."""
        with self.connection() as con:
            row = con.execute("SELECT value FROM settings WHERE key = ?",
                              (key,)).fetchone()
        return row["value"] if row else ""

    def save_setting(self, key: str, value: str):
        with self.connection() as con:
            con.execute("INSERT INTO settings(key, value) VALUES(?, ?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (key, str(value)))
        return value

    def outside(self):
        """Si ALPHA puede salir a internet, y desde dónde mira el tiempo.

        Apagado mientras no se encienda. Todo lo demás de ALPHA vive en este
        PC, así que esto no se da por supuesto en ningún sitio.
        """
        with self.connection() as con:
            rows = con.execute(
                "SELECT key,value FROM settings WHERE key IN ('outside','place')")
            saved = {row["key"]: row["value"] for row in rows}
        return {"allowed": saved.get("outside") == "si",
                "place": saved.get("place", "")[:60]}

    def save_outside(self, allowed, place=None):
        # Apagar no borra la ciudad: volver a encenderlo no deberia obligarte a
        # escribirla otra vez.
        if place is None:
            place = self.outside()["place"]
        self.save_setting("outside", "si" if allowed else "no")
        self.save_setting("place", " ".join(str(place or "").split())[:60])
        return self.outside()

    def owner(self):
        """Quién usa ALPHA, si lo ha dicho. Vive en este PC y no sale de aquí."""
        with self.connection() as con:
            rows = con.execute("SELECT key,value FROM settings WHERE key IN ('name','about')")
            saved = {row["key"]: row["value"] for row in rows}
        return {"name": saved.get("name", ""), "about": saved.get("about", "")}

    def save_owner(self, name, about):
        """Guarda el nombre y la línea de contexto, en una sola línea cada uno.

        Los dos acaban dentro de las instrucciones del modelo, así que se les quitan
        los saltos: una línea nueva ahí podría hacerse pasar por una instrucción más.
        """
        name, about = " ".join(str(name).split()), " ".join(str(about).split())
        if len(name) > NAME_LIMIT:
            raise Problem(f"El nombre no puede pasar de {NAME_LIMIT} caracteres.")
        if len(about) > ABOUT_LIMIT:
            raise Problem(f"Esa descripción no puede pasar de {ABOUT_LIMIT} caracteres.")
        with self.connection() as con:
            con.executemany("INSERT INTO settings(key,value) VALUES(?,?) "
                            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            [("name", name), ("about", about)])
        return {"owner": {"name": name, "about": about}}

    def spoken_context(self, pid, pairs=12):
        """Lo último que se habló o escribió en el proyecto, para que ALPHA lo recuerde.

        Van los dos lados de la conversación, en orden, sin los comandos: «/notas»
        volcaría todas las notas dentro del contexto y desplazaría lo que sí importa.
        """
        with self.connection() as con:
            rows = con.execute(
                "SELECT speaker,body FROM (SELECT id,speaker,body FROM turns "
                "WHERE project=? ORDER BY id DESC LIMIT ?) ORDER BY id",
                (pid, 2 * pairs + 4)).fetchall()
        return [(row["speaker"], row["body"]) for row in said(rows)][-2 * pairs:]

    def open(self, pid):
        with self.connection() as con:
            return self._workspace(con, pid)

    def create(self, name):
        name = name.strip()
        if not 1 <= len(name) <= 70:
            raise Problem("Usa entre 1 y 70 caracteres.")
        with self.connection() as con:
            try:
                pid = con.execute("INSERT INTO workspaces(name) VALUES (?)", (name,)).lastrowid
            except sqlite3.IntegrityError:
                raise Problem("Ya existe un proyecto con ese nombre.", "PROJECT_EXISTS", 409) from None
            return self._workspace(con, pid)

    def snapshot(self) -> bytes:
        """Una copia íntegra de la base, aunque ALPHA esté escribiendo en ella.

        Copiar el archivo a mano mientras hay una escritura a medias da una base rota
        que parece buena hasta que hace falta.
        """
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "alpha.db"
            with closing(sqlite3.connect(self.path, timeout=8)) as source, \
                    closing(sqlite3.connect(target)) as copy:
                source.backup(copy)
            return target.read_bytes()

    def everything(self):
        """Todo lo guardado, para poder leerlo sin ALPHA y sin SQLite."""
        with self.connection() as con:
            out = []
            for project in con.execute("SELECT id,name,notes FROM workspaces ORDER BY id"):
                pid = project["id"]
                out.append({
                    "name": project["name"], "notes": project["notes"],
                    "pending": [dict(row) for row in con.execute(
                        "SELECT text,due,done,created FROM pending WHERE project=? "
                        "ORDER BY done!='' , due='' , due, id", (pid,))],
                    "meetings": [dict(row) for row in con.execute(
                        "SELECT title,held,source,minutes FROM meetings WHERE project=? "
                        "ORDER BY id", (pid,))],
                    "entries": [dict(row) for row in con.execute(
                        "SELECT text,stamp FROM entries WHERE project=? ORDER BY id",
                        (pid,))],
                    "papers": [dict(row) for row in con.execute(
                        "SELECT name,added,body FROM papers WHERE project=? ORDER BY id",
                        (pid,))],
                    "turns": [dict(row) for row in con.execute(
                        "SELECT speaker,body,stamp FROM turns WHERE project=? ORDER BY id",
                        (pid,))]})
            return out

    def set_folder(self, pid, folder):
        """La carpeta del proyecto en el disco. Se comprueba que exista: una
        carpeta inventada daria una orden que falla cada vez que se dice."""
        folder = " ".join(str(folder or "").split())[:FOLDER_LIMIT]
        if folder:
            path = Path(folder).expanduser()
            if not path.is_dir():
                raise Problem("Esa carpeta no existe en este PC.", "FOLDER_MISSING", 400)
            folder = str(path)
        with self.connection() as con:
            self._project(con, pid)
            con.execute("UPDATE workspaces SET folder=? WHERE id=?", (folder, pid))
        return {"folder": folder}

    def folders(self):
        """La carpeta de cada proyecto que tenga una, para poder abrirla."""
        with self.connection() as con:
            return [{"name": row["name"], "folder": row["folder"], "id": row["id"]}
                    for row in con.execute(
                        "SELECT id,name,folder FROM workspaces WHERE folder<>'' ORDER BY name")]

    def rename(self, pid, name):
        name = " ".join(str(name).split())
        if not 1 <= len(name) <= 70:
            raise Problem("Usa entre 1 y 70 caracteres.")
        with self.connection() as con:
            self._project(con, pid)
            try:
                con.execute("UPDATE workspaces SET name=? WHERE id=?", (name, pid))
            except sqlite3.IntegrityError:
                raise Problem("Ya existe un proyecto con ese nombre.",
                              "PROJECT_EXISTS", 409) from None
            return self._workspace(con, pid)

    def remove(self, pid):
        """Borra un proyecto con todo lo suyo: notas, reuniones, pendientes y lo hablado.

        No se puede borrar el último que quede: ALPHA sin ningún proyecto no sabría
        dónde escribir la siguiente nota.
        """
        with self.connection() as con:
            self._project(con, pid)
            left = con.execute("SELECT count(*) FROM workspaces").fetchone()[0]
            if left <= 1:
                raise Problem("No puedes borrar el único proyecto que queda.",
                              "LAST_PROJECT", 409)
            con.execute("DELETE FROM workspaces WHERE id=?", (pid,))
            first = con.execute("SELECT id FROM workspaces ORDER BY id").fetchone()[0]
            return self._workspace(con, first)

    def clear(self, pid):
        with self.connection() as con:
            con.execute("DELETE FROM turns WHERE project=?", (pid,))
            return self._workspace(con, pid)

    def save(self, data):
        texts = [data[key] for key in ("notes", "source", "minutes")]
        if any(len(value) > 500000 for value in texts):
            raise Problem("Divide las notas o el acta en bloques de hasta 500.000 caracteres.")
        with self.connection() as con:
            changed = con.execute(
                "UPDATE workspaces SET notes=?,source=?,minutes=?,revision=revision+1 "
                "WHERE id=? AND revision=?", (*texts, data["id"], data["revision"]))
            if not changed.rowcount:
                raise Problem("Cambios en otra ventana. Copia tus textos antes de recargar.",
                              "REVISION_CONFLICT", 409)
            return {"revision": data["revision"] + 1}

    def put_minutes(self, pid, text):
        """Dejar el acta en el proyecto, sin pisar lo que estes escribiendo.

        `save` pide la revision porque dos ventanas pueden editar a la vez.
        Aqui escribe ALPHA sola, asi que lee la revision y escribe en la MISMA
        transaccion: nadie se cuela en medio. Pedirle la revision a quien llama
        seria pedirle que adivine la de dentro.
        """
        with self.connection() as con:
            self._project(con, pid)
            con.execute("UPDATE workspaces SET minutes=?,revision=revision+1 "
                        "WHERE id=?", (str(text), pid))
            return self._workspace(con, pid)

    def keep_meeting(self, pid, title="", which=0):
        """Guarda la reunión abierta y deja el proyecto listo para la siguiente.

        Antes, empezar otra reunión borraba la anterior tras un aviso: si no habías
        descargado el Word, se perdía. Guardarlas es lo que convierte las reuniones en
        memoria y no en un borrador de usar y tirar.
        """
        with self.connection() as con:
            project = self._project(con, pid)
            if not (project["source"].strip() or project["minutes"].strip()):
                raise Problem("No hay ninguna reunión abierta que guardar.", "NO_MEETING")
            title = " ".join(str(title).split())[:TITLE_LIMIT]
            if which and not title:
                # Actualizar sin escribir nombre conserva el que tenía: recalcularlo
                # renombraba la reunión a la primera línea de su acta.
                kept = con.execute("SELECT title FROM meetings WHERE id=? AND project=?",
                                   (which, pid)).fetchone()
                title = kept["title"] if kept else ""
            title = title or self._called(project)
            if which:
                # Reabrir una guardada y volver a guardarla la actualiza. Dejar dos
                # actas de la misma reunión es memoria que miente.
                changed = con.execute(
                    "UPDATE meetings SET title=?,source=?,minutes=? WHERE id=? AND project=?",
                    (title, project["source"], project["minutes"], which, pid))
                if not changed.rowcount:
                    raise Problem("Esa reunión ya no está.", "MEETING_GONE", 409)
            else:
                con.execute("INSERT INTO meetings(project,title,source,minutes,held) "
                            "VALUES(?,?,?,?,?)",
                            (pid, title, project["source"], project["minutes"],
                             datetime.now().isoformat(timespec="seconds")))
            con.execute("UPDATE workspaces SET source='',minutes='',revision=revision+1 "
                        "WHERE id=?", (pid,))
            return self._workspace(con, pid)

    @staticmethod
    def _called(project):
        """Sin título, la reunión se llama por su primera línea con algo que decir.

        Saltándose los encabezados, que son los que primero aparecen: una reunión
        llamada «ACUERDOS» no se distingue de la siguiente.
        """
        for line in (project["minutes"] or project["source"]).splitlines():
            line = " ".join(line.split())
            if line.startswith("[") and "]" in line:
                line = line.split("]", 1)[1].strip()
            if len(line) > 3 and line != line.upper():
                return line[:TITLE_LIMIT]
        return "Reunión sin título"

    def meetings(self, pid):
        with self.connection() as con:
            self._project(con, pid)
            return {"meetings": self._meetings(con, pid)}

    @staticmethod
    def _meetings(con, pid):
        return [{"id": row["id"], "title": row["title"], "held": row["held"],
                 "day": told(row["held"])}
                for row in con.execute(
                    "SELECT id,title,held FROM meetings WHERE project=? ORDER BY id DESC",
                    (pid,))]

    def meeting(self, pid, which):
        """Devuelve una reunión guardada, para volver a verla o exportarla."""
        with self.connection() as con:
            self._project(con, pid)
            row = con.execute("SELECT id,title,source,minutes,held FROM meetings "
                              "WHERE id=? AND project=?", (which, pid)).fetchone()
            if row is None:
                raise Problem("Esa reunión ya no está.", "MEETING_GONE", 409)
            return {"meeting": dict(row, day=told(row["held"]))}

    def add_note(self, pid, text):
        """Apunta algo, con su fecha. La voz apunta, no transcribe.

        Antes esto se pegaba al final de un único bloque de texto: sin fecha, sin poder
        quitar uno solo, y creciendo hasta ser una pared. Ahora cada apunte es suyo.
        """
        text = " ".join(str(text).split())
        if not 1 <= len(text) <= NOTE_LIMIT:
            raise Problem("La nota tiene que caber en una frase.")
        with self.connection() as con:
            self._project(con, pid)
            con.execute("INSERT INTO entries(project,text,stamp) VALUES (?,?,?)",
                        (pid, text, datetime.now().isoformat(timespec="seconds")))
            return {"entries": self._entries(con, pid)}

    def drop_note(self, pid, which):
        with self.connection() as con:
            self._project(con, pid)
            changed = con.execute("DELETE FROM entries WHERE id=? AND project=?",
                                  (which, pid))
            if not changed.rowcount:
                raise Problem("Ese apunte ya no está.", "NOTE_GONE", 409)
            return {"entries": self._entries(con, pid)}

    @staticmethod
    def _entries(con, pid):
        rows = con.execute("SELECT id,text,stamp FROM entries WHERE project=? "
                           "ORDER BY id DESC", (pid,))
        return [dict(row) | {"day": told(dict(row)["stamp"])} for row in rows]

    def add_turn(self, pid, question, answer, note=None):
        stamp = datetime.now().strftime("%d/%m %H:%M")
        with self.connection() as con:
            if note is not None:
                con.execute("INSERT INTO entries(project,text,stamp) VALUES (?,?,?)",
                            (pid, " ".join(str(note).split()),
                             datetime.now().isoformat(timespec="seconds")))
            con.executemany("INSERT INTO turns(project,speaker,body,stamp) VALUES(?,?,?,?)",
                            [(pid, "Tú", question, stamp), (pid, "ALPHA", answer, stamp)])
