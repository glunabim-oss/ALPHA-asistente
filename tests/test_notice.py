"""Lo que ALPHA nota sin que se lo pidas.

Lo que se vigila aquí no es que note cosas: es que **no sea pesado**. Un
asistente que suelta una lista al abrir, o que repite lo mismo cada día, se
convierte en algo que cierras sin leer.
"""

import shutil
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from motor.notice import STALE_DAYS, noticed
from motor.projects import Projects

HOY = date(2026, 12, 23)


class NoticeTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.projects = Projects(root)

    def _meeting(self, held, minutes="", source="[00:00:01] hola"):
        with self.projects.connection() as con:
            con.execute("INSERT INTO meetings(project,title,source,minutes,held) "
                        "VALUES(1,'Hidrotec',?,?,?)", (source, minutes, held))

    def _pendings(self, how_many, days_ago):
        made = (HOY - timedelta(days=days_ago)).isoformat()
        with self.projects.connection() as con:
            for n in range(how_many):
                con.execute("INSERT INTO pending(project,text,due,done,created,rung) "
                            "VALUES(1,?,'','',?,'')", ("cosa %d" % n, made))

    def test_a_new_alpha_has_nothing_to_say(self):
        self.assertEqual(noticed(self.projects, HOY)["say"], "")

    def test_a_recorded_meeting_without_minutes(self):
        self._meeting("2026-12-20")
        said = noticed(self.projects, HOY)["say"]
        self.assertIn("Hidrotec", said)
        self.assertIn("20 de diciembre", said)
        self.assertIn("sin acta", said)

    def test_a_meeting_recorded_today_is_left_alone(self):
        # No se avisa de que falta el acta de algo grabado hace diez minutos.
        self._meeting(HOY.isoformat())
        self.assertEqual(noticed(self.projects, HOY)["say"], "")

    def test_a_meeting_with_minutes_is_not_mentioned(self):
        self._meeting("2026-12-20", minutes="ACUERDOS\nNada.")
        self.assertEqual(noticed(self.projects, HOY)["say"], "")

    def test_an_imported_meeting_never_recorded_is_not_mentioned(self):
        # Sin transcripción no la grabaste tú: no hay nada que pasar a limpio.
        self._meeting("2026-12-20", source="")
        self.assertEqual(noticed(self.projects, HOY)["say"], "")

    def test_it_says_one_thing_not_a_list(self):
        self._meeting("2026-12-20")
        self._pendings(5, STALE_DAYS + 3)
        said = noticed(self.projects, HOY)["say"]
        self.assertIn("sin acta", said)
        self.assertNotIn("sin fecha", said)

    def test_it_never_says_the_same_thing_twice_running(self):
        self._meeting("2026-12-20")
        self.assertNotEqual(noticed(self.projects, HOY)["say"], "")
        self.assertEqual(noticed(self.projects, HOY)["say"], "",
                         "repitió la misma observación al abrir otra vez")

    def test_the_next_one_in_line_gets_its_turn(self):
        self._meeting("2026-12-20")
        self._pendings(4, STALE_DAYS + 3)
        self.assertIn("sin acta", noticed(self.projects, HOY)["say"])
        self.assertIn("sin fecha", noticed(self.projects, HOY)["say"])

    def test_old_undated_pendings_only_once_there_are_a_few(self):
        self._pendings(2, STALE_DAYS + 3)
        self.assertEqual(noticed(self.projects, HOY)["say"], "")
        self._pendings(1, STALE_DAYS + 3)
        self.assertIn("3 cosas", noticed(self.projects, HOY)["say"])

    def test_pendings_from_last_week_are_not_old_yet(self):
        self._pendings(5, 4)
        self.assertEqual(noticed(self.projects, HOY)["say"], "")

    def test_a_dated_pending_is_the_agendas_business_not_this(self):
        made = (HOY - timedelta(days=STALE_DAYS + 3)).isoformat()
        with self.projects.connection() as con:
            for n in range(5):
                con.execute("INSERT INTO pending(project,text,due,done,created,rung) "
                            "VALUES(1,?,'2026-12-24','',?,'')", ("cosa %d" % n, made))
        self.assertEqual(noticed(self.projects, HOY)["say"], "")

    def test_once_it_stops_being_true_it_can_be_said_again(self):
        # Si no se olvidara, callaría para siempre sobre eso.
        self._meeting("2026-12-20")
        self.assertNotEqual(noticed(self.projects, HOY)["say"], "")
        with self.projects.connection() as con:
            con.execute("UPDATE meetings SET minutes='ACUERDOS'")
        self.assertEqual(noticed(self.projects, HOY)["say"], "")
        with self.projects.connection() as con:
            con.execute("UPDATE meetings SET minutes=''")
        self.assertIn("sin acta", noticed(self.projects, HOY)["say"])
