"""Persistencia de proyectos. Una conexión y transacción por operación."""
from contextlib import contextmanager, closing
from datetime import date, datetime
from pathlib import Path
import sqlite3

from .contracts import Problem
from .context import ABOUT_LIMIT, NAME_LIMIT
from .pending import TEXT_LIMIT as PENDING_LIMIT, horizon, spoken
from .memory import said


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
                minutes TEXT NOT NULL DEFAULT '', revision INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS turns(
                id INTEGER PRIMARY KEY, project INTEGER REFERENCES workspaces(id) ON DELETE CASCADE,
                speaker TEXT NOT NULL, body TEXT NOT NULL, stamp TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS turns_project ON turns(project,id);
            CREATE TABLE IF NOT EXISTS pending(
                id INTEGER PRIMARY KEY,
                project INTEGER REFERENCES workspaces(id) ON DELETE CASCADE,
                text TEXT NOT NULL, due TEXT NOT NULL DEFAULT '',
                done TEXT NOT NULL DEFAULT '', created TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS pending_project ON pending(project,done);
            CREATE TABLE IF NOT EXISTS settings(
                key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
            INSERT OR IGNORE INTO workspaces(id, name) VALUES(1,'Personal');
            """)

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
                "history": self._history(con, pid), "pending": self._pending(con, pid)}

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
                date.fromisoformat(when)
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
                                          date.fromisoformat(item["due"]) > until):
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

    def add_note(self, pid, text):
        """Añade una nota sin guardar la conversación. La voz apunta, no transcribe."""
        text = text.strip()
        if not 1 <= len(text) <= 2000:
            raise Problem("La nota tiene que caber en una frase.")
        with self.connection() as con:
            self._project(con, pid)
            con.execute("UPDATE workspaces SET notes=trim(notes||char(10)||?,char(10)),"
                        "revision=revision+1 WHERE id=?", (text, pid))
            project = self._project(con, pid)
            return {"notes": project["notes"], "revision": project["revision"]}

    def add_turn(self, pid, question, answer, note=None):
        stamp = datetime.now().strftime("%d/%m %H:%M")
        with self.connection() as con:
            if note is not None:
                con.execute("UPDATE workspaces SET notes=trim(notes||char(10)||?,char(10)),"
                            "revision=revision+1 WHERE id=?", (note, pid))
            con.executemany("INSERT INTO turns(project,speaker,body,stamp) VALUES(?,?,?,?)",
                            [(pid, "Tú", question, stamp), (pid, "ALPHA", answer, stamp)])
