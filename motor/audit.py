"""Bitácora técnica separada del historial. Sin campos de texto libre."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from . import VERSION

GENESIS = "0" * 64
PHASES = {"START", "RUN", "OK", "REJECT", "ERROR"}
RECENT = 5  # Cuantas corridas cuentan como «ultimamente».
COLUMNS = ("seq", "utc", "version", "run_id", "action", "phase", "code", "elapsed_ms")


class AuditError(Exception):
    """No se pudo acreditar la integridad o persistencia de la bitácora."""


def digest(previous: str, values: tuple) -> str:
    canonical = json.dumps(values, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(previous.encode("ascii") + b"\n" + canonical).hexdigest()


def head(db):
    row = db.execute("SELECT seq, hash FROM checkpoint WHERE id=1").fetchone()
    if not row:
        raise AuditError()
    return tuple(row)


def snapshot(db, *, through=None, exclude=None, limit=100):
    """Validar todo el historial, incluida la cola posterior al comprobante."""
    db.execute("BEGIN")
    total, expected = head(db)
    end = total if through is None else through
    if not 0 <= end <= total:
        raise AuditError()
    pending, recent = set(), []
    last, previous = 0, GENESIS
    version, anchor = VERSION, GENESIS
    for row in db.execute("SELECT * FROM events ORDER BY seq"):
        values, parent, current = row[:-2], row[-2], row[-1]
        if row[0] != last + 1 or previous != parent or digest(previous, values) != current:
            raise AuditError()
        last, previous = row[0], current
        if last > end:
            continue
        version, anchor = row[2], current
        run_id, phase = row[3], row[5]
        if phase == "START":
            pending.add(run_id)
        elif phase in ("OK", "ERROR", "REJECT"):
            pending.discard(run_id)
        if last > end - limit:
            recent.append(dict(zip(COLUMNS, values), previous=parent, hash=current))
    if (last, previous) != (total, expected):
        raise AuditError()
    pending.discard(exclude)
    return {"version": version, "verified": True, "count": end, "head": anchor,
            "snapshot_run": exclude, "unfinished": sorted(pending), "events": recent}


class Audit:
    def __init__(self, root: Path):
        self.path = root / "audit.sqlite"
        root.mkdir(parents=True, exist_ok=True)
        new = not self.path.exists()
        with closing(sqlite3.connect(self.path, timeout=8)) as db, db:
            if new:
                db.executescript("""
                    BEGIN IMMEDIATE;
                    CREATE TABLE IF NOT EXISTS events(
                        seq INTEGER PRIMARY KEY, utc TEXT NOT NULL, version TEXT NOT NULL,
                        run_id TEXT NOT NULL, action TEXT NOT NULL, phase TEXT NOT NULL,
                        code TEXT NOT NULL, elapsed_ms INTEGER NOT NULL,
                        previous TEXT NOT NULL, hash TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS checkpoint(
                        id INTEGER PRIMARY KEY CHECK(id=1), seq INTEGER NOT NULL, hash TEXT NOT NULL);
                    CREATE TRIGGER IF NOT EXISTS reject_update BEFORE UPDATE ON events
                        BEGIN SELECT RAISE(ABORT,'append only'); END;
                    CREATE TRIGGER IF NOT EXISTS reject_delete BEFORE DELETE ON events
                        BEGIN SELECT RAISE(ABORT,'append only'); END;
                """)
                db.execute("INSERT OR IGNORE INTO checkpoint VALUES(1,0,?)", (GENESIS,))
        self.report(limit=0)

    def _connect(self):
        # No recrear silenciosamente una bitácora borrada durante la sesión.
        return sqlite3.connect(self.path.resolve().as_uri() + "?mode=rw", uri=True, timeout=8)

    def append(self, run_id, action, phase, code, elapsed_ms):
        if not (re.fullmatch("[a-f0-9]{32}", run_id)
                and re.fullmatch("[a-z_]{1,32}", action)
                and phase in PHASES and re.fullmatch("[A-Z][A-Z0-9_]{1,47}", code)):
            raise AuditError()
        try:
            with closing(self._connect()) as db, db:
                # Serializa las escrituras, incluso entre dos instancias de ALPHA.
                db.execute("BEGIN IMMEDIATE")
                index, previous = head(db)
                tail = db.execute("SELECT * FROM events ORDER BY seq DESC LIMIT 1").fetchone()
                if tail:
                    if ((tail[0], tail[-1]) != (index, previous)
                            or digest(tail[-2], tail[:-2]) != previous):
                        raise AuditError()
                elif (index, previous) != (0, GENESIS):
                    raise AuditError()
                now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
                row = (index + 1, now, VERSION, run_id, action, phase, code, elapsed_ms)
                current = digest(previous, row)
                db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?,?)", (*row, previous, current))
                db.execute("UPDATE checkpoint SET seq=?,hash=? WHERE id=1", (index + 1, current))
        except (sqlite3.Error, UnicodeError, TypeError, ValueError) as exc:
            raise AuditError() from exc

    def timings(self, actions=None):
        """Cuánto tarda de verdad cada operación, según lo que ya quedó registrado.

        Esto no es un banco de pruebas: son los tiempos del uso real en esta máquina.
        Un número medido aquí vale más que cualquiera que yo calcule en otro sitio.
        """
        # `with` sobre una conexion de sqlite cierra la transaccion, NO la
        # conexion. Sin closing() cada medicion dejaba un descriptor abierto
        # hasta que pasara el recolector.
        with closing(self._connect()) as con, con:
            rows = con.execute(
                "SELECT action, elapsed_ms FROM events WHERE phase='OK' AND elapsed_ms>0"
                + (" AND action IN (%s)" % ",".join("?" * len(actions)) if actions else "")
                + " ORDER BY seq", actions or ()).fetchall()
        buckets = {}
        for action, elapsed in rows:
            buckets.setdefault(action, []).append(elapsed)
        out = []
        for action, history in sorted(buckets.items()):
            # En orden, para poder mirar las ultimas aparte: cuando algo cambia,
            # la mediana de toda la historia tapa justo lo que se quiere ver.
            recent = sorted(history[-RECENT:])
            times = sorted(history)
            out.append({"action": action, "runs": len(times),
                        "median_ms": times[len(times) // 2],
                        "slowest_ms": times[-1],
                        "p90_ms": times[min(len(times) - 1, int(len(times) * 0.9))],
                        "recent": len(recent),
                        "recent_ms": recent[len(recent) // 2]})
        return out

    def report(self, exclude=None, limit=100):
        """Comprueba la cadena completa en una instantánea y devuelve solo el tramo reciente."""
        try:
            with closing(self._connect()) as db, db:
                return snapshot(db, exclude=exclude, limit=limit)
        except (sqlite3.Error, UnicodeError, TypeError, ValueError) as exc:
            raise AuditError() from exc
