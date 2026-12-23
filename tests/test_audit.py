"""Resistencia a fallos sobre bases desechables, sin datos de usuarios."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
import uuid

from motor.audit import Audit, AuditError
from motor.contracts import Problem
from motor.harness import Harness
from motor.projects import Projects
from motor.services import Assistant, Engines


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.log = Audit(self.root)
        self.key = uuid.uuid4().hex
        self.log.append(self.key, "open", "START", "RECEIVED", 0)

    def test_interrupted_work_is_visible_after_restart(self):
        self.assertEqual(Audit(self.root).report()["unfinished"], [self.key])

    def test_sql_protects_history(self):
        with closing(sqlite3.connect(self.log.path)) as db:
            for query in ("DELETE FROM events", "UPDATE events SET code='CHANGED'"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(query)

    def test_detects_corrupt_interior_event(self):
        self.log.append(self.key, "open", "OK", "DONE", 1)
        with closing(sqlite3.connect(self.log.path)) as db, db:
            db.execute("DROP TRIGGER reject_update")
            db.execute("UPDATE events SET elapsed_ms=99 WHERE seq=1")
        with self.assertRaises(AuditError):
            self.log.report()
        with self.assertRaises(AuditError):
            Audit(self.root)

    def test_detects_removed_tail(self):
        with closing(sqlite3.connect(self.log.path)) as db, db:
            db.execute("DROP TRIGGER reject_delete")
            db.execute("DELETE FROM events")
        with self.assertRaises(AuditError):
            self.log.report()

    def test_concurrent_writers_are_serialized(self):
        def finish(_):
            self.log.append(uuid.uuid4().hex, "diagnostic", "START", "RECEIVED", 1)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(finish, range(12)))
        self.assertEqual(self.log.report()["count"], 13)

    def test_no_execution_without_audit(self):
        projects = Projects(self.root)
        harness = Harness(Assistant(projects, Engines(None, None, None, None, None)), self.log)
        self.log.path.rename(self.root / "unavailable.sqlite")
        data = b'{"name":"forbidden"}'
        with self.assertRaises(Problem) as raised:
            harness.run(uuid.uuid4().hex, "create", len(data), lambda n: data)
        self.assertEqual(raised.exception.code, "AUDIT_UNAVAILABLE")
        self.assertEqual(len(projects.open(1)["projects"]), 1)
