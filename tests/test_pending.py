"""Lo que queda por hacer, y las fechas dichas hablando.

La regla que se prueba aquí una y otra vez: una fecha nunca se adivina.
"""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

from motor.actions import Actions
from motor.contracts import Problem
from motor.pending import as_date, due, horizon, key_words, spoken
from motor.projects import Projects

WEDNESDAY = date(2026, 12, 23)


class DateTests(unittest.TestCase):
    def check(self, said, when, rest):
        read, left = due(said, WEDNESDAY)
        self.assertEqual((read.isoformat() if read else None, left), (when, rest), said)

    def test_the_plain_ways_of_saying_a_day(self):
        self.check("llamar a Hidrotec hoy", "2026-12-23", "llamar a Hidrotec")
        self.check("pagar el seguro mañana", "2026-12-24", "pagar el seguro")
        self.check("comprar filtros pasado mañana", "2026-12-25", "comprar filtros")

    def test_a_weekday_means_the_next_one(self):
        self.check("llamar el viernes", "2026-12-25", "llamar")
        # Dicho en viernes, «el viernes» es el de dentro de siete días, no hoy.
        again, _ = due("llamar el viernes", date(2026, 12, 25))
        self.assertEqual(again.isoformat(), "2027-01-01")

    def test_a_date_with_its_month(self):
        self.check("pagar el seguro el 5 de enero", "2027-01-05", "pagar el seguro")
        self.check("revisar el 30 de diciembre", "2026-12-30", "revisar")

    def test_counting_days_and_weeks(self):
        self.check("mandar los planos en 3 días", "2026-12-26", "mandar los planos")
        self.check("revisar en 2 semanas", "2027-01-06", "revisar")
        self.check("mirar esto la semana que viene", "2026-12-30", "mirar esto")

    def test_what_is_not_understood_is_left_without_a_date(self):
        """Inventar un vencimiento es peor que no tener ninguno: parece un dato."""
        self.check("terminar el informe", None, "terminar el informe")
        self.check("llamar cuando pueda", None, "llamar cuando pueda")
        self.check("cerrar el 31 de febrero", None, "cerrar el 31 de febrero")

    def test_the_past_is_not_a_deadline(self):
        """«El informe del lunes pasado» no vence el lunes que viene."""
        self.check("revisar el informe del lunes pasado", None,
                   "revisar el informe del lunes pasado")
        self.check("repasar el acta del viernes", None, "repasar el acta del viernes")

    def test_a_deadline_is_a_deadline(self):
        """Pero «antes del viernes» sí lo es, y es como se habla."""
        self.check("enviar el acta antes del viernes", "2026-12-25", "enviar el acta")
        self.check("entregar hasta el 5 de enero", "2027-01-05", "entregar")
        self.check("preparar la reunión de mañana", "2026-12-24", "preparar la reunión")

    def test_the_text_keeps_the_words_as_they_were_said(self):
        """Si se recorta sobre el texto aplanado, «VEX-03» vuelve a perderse."""
        self.check("mandar el VEX-03 a Bovone mañana", "2026-12-24",
                   "mandar el VEX-03 a Bovone")


class SpokenTests(unittest.TestCase):
    def test_a_date_is_said_in_relation_to_today(self):
        """«El 25» obliga a calcular; lo que importa es si es hoy o si ya venció."""
        self.assertEqual(spoken("2026-12-23", WEDNESDAY), "hoy")
        self.assertEqual(spoken("2026-12-24", WEDNESDAY), "mañana")
        self.assertEqual(spoken("2026-12-25", WEDNESDAY), "el viernes 25 de diciembre")
        self.assertTrue(spoken("2026-12-20", WEDNESDAY).startswith("vencido desde"))

    def test_no_date_and_a_broken_date_read_the_same(self):
        self.assertEqual(spoken("", WEDNESDAY), "sin fecha")
        self.assertEqual(spoken("no es una fecha", WEDNESDAY), "sin fecha")

    def test_the_words_that_carry_weight(self):
        self.assertEqual(key_words("lo del seguro"), ["seguro"])
        self.assertEqual(key_words("ya eso de la cosa"), [])


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))

    def test_the_dated_ones_come_first_and_the_nearest_of_those(self):
        self.projects.add_pending(1, "sin fecha")
        self.projects.add_pending(1, "más lejos", "2027-01-05")
        self.projects.add_pending(1, "mañana mismo", "2026-12-24")
        self.assertEqual([row["text"] for row in self.projects.pending(1)["pending"]],
                         ["mañana mismo", "más lejos", "sin fecha"])

    def test_what_is_done_stops_appearing_but_is_not_erased(self):
        out = self.projects.add_pending(1, "llamar a Hidrotec")
        which = out["pending"][0]["id"]
        self.assertEqual(self.projects.finish_pending(1, which)["finished"], "llamar a Hidrotec")
        self.assertEqual(self.projects.pending(1)["pending"], [])
        with self.connection() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM pending").fetchone()[0], 1)

    def connection(self):
        return self.projects.connection()

    def test_finishing_something_that_is_not_there_is_refused(self):
        with self.assertRaises(Problem):
            self.projects.finish_pending(1, 999)

    def test_each_project_keeps_its_own(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        self.projects.add_pending(other, "lo de la torre")
        self.assertEqual(self.projects.pending(1)["pending"], [])
        self.assertEqual(len(self.projects.pending(other)["pending"]), 1)

    def test_a_pending_item_has_a_limit(self):
        with self.assertRaises(Problem):
            self.projects.add_pending(1, "x" * 301)
        with self.assertRaises(Problem):
            self.projects.add_pending(1, "   ")


class SpeakingTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        self.actions = Actions(self.projects)

    def run_(self, heard):
        return self.actions.run(1, heard)

    def test_asking_with_nothing_pending(self):
        self.assertEqual(self.run_("qué tengo pendiente")["answer"],
                         "No tienes nada pendiente aquí.")

    def test_remembering_and_then_asking(self):
        said = self.run_("recuérdame llamar a Hidrotec mañana")
        self.assertEqual(said["acted"], "ACT_REMIND")
        self.assertIn("mañana", said["answer"])
        listed = self.run_("qué tengo pendiente")
        self.assertEqual(listed["acted"], "ACT_PENDING")
        self.assertIn("llamar a Hidrotec", listed["answer"])
        self.assertNotIn("\n", listed["answer"], "se lee en voz alta: una sola línea")

    def test_something_overdue_says_so(self):
        """Con uno solo basta su propia fecha; el resumen sobraría."""
        self.projects.add_pending(1, "pagar el seguro", "2020-01-01")
        said = self.run_("qué tengo pendiente")["answer"]
        self.assertIn("vencido desde", said)
        self.assertNotIn("pasó de fecha", said)

    def test_with_several_the_overdue_ones_are_counted_and_come_first(self):
        self.projects.add_pending(1, "pagar el seguro", "2020-01-01")
        self.run_("recuérdame llamar a Hidrotec")
        said = self.run_("qué tengo pendiente")["answer"]
        self.assertIn("Una ya pasó de fecha", said)
        self.assertLess(said.index("seguro"), said.index("Hidrotec"))

    def test_it_is_given_as_done_by_what_you_call_it(self):
        """Nadie repite el pendiente tal cual lo apuntó."""
        self.run_("recuérdame pagar el seguro del coche")
        done = self.run_("ya hice lo del seguro")
        self.assertEqual(done["acted"], "ACT_DONE")
        self.assertEqual(self.projects.pending(1)["pending"], [])

    def test_when_there_is_any_doubt_it_asks(self):
        """Dar por hecho el que no era deja la tarea de verdad sin aparecer nunca más."""
        self.run_("recuérdame llamar a Hidrotec")
        self.run_("recuérdame llamar a Bovone")
        asked = self.run_("ya llamé")
        self.assertEqual(asked["acted"], "ACT_ASKED")
        self.assertEqual(len(self.projects.pending(1)["pending"]), 2)

    def test_a_reminder_with_no_text_asks_for_it(self):
        self.assertEqual(self.run_("recuérdame")["acted"], "ACT_ASKED")
        self.assertEqual(self.run_("recuérdame mañana")["acted"], "ACT_ASKED")

    def test_asking_for_what_is_pending_is_not_a_new_reminder(self):
        """«Recuérdame qué tengo pendiente» es una pregunta, no un pendiente llamado así."""
        self.assertEqual(self.run_("recuérdame qué tengo pendiente")["acted"], "ACT_PENDING")
        self.assertEqual(self.projects.pending(1)["pending"], [])


class AgendaTests(unittest.TestCase):
    """«Qué tengo para hoy» no es de un proyecto: es de todos."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        self.actions = Actions(self.projects)
        self.tower = self.projects.create("Torre Norte")["project"]["id"]
        today = date.today()
        self.projects.add_pending(1, "pagar el seguro",
                                  (today - timedelta(days=3)).isoformat())
        self.projects.add_pending(self.tower, "llamar a Hidrotec", today.isoformat())
        self.projects.add_pending(self.tower, "revisar el VEX-03",
                                  (today + timedelta(days=90)).isoformat())
        self.projects.add_pending(self.tower, "terminar el informe")

    def test_today_includes_what_already_passed(self):
        """Haber vencido no lo quita de en medio: sigue siendo de hoy, y antes."""
        rows = self.projects.agenda("today")["agenda"]
        self.assertEqual([row["text"] for row in rows], ["pagar el seguro", "llamar a Hidrotec"])

    def test_the_week_ends_on_sunday(self):
        monday = date(2026, 12, 21)
        self.assertEqual(horizon("week", monday), date(2026, 12, 27))
        self.assertEqual(horizon("week", date(2026, 12, 27)), date(2026, 12, 27))

    def test_everything_includes_what_has_no_date(self):
        rows = self.projects.agenda("all")["agenda"]
        self.assertEqual(len(rows), 4)
        self.assertIn("terminar el informe", [row["text"] for row in rows])

    def test_it_says_which_project_each_one_is_from(self):
        """Sin el proyecto, «llamar a Hidrotec» no dice desde dónde hay que llamar."""
        said = self.actions.run(1, "qué tengo para hoy")
        self.assertEqual(said["acted"], "ACT_AGENDA")
        self.assertIn("En Torre Norte, llamar a Hidrotec", said["answer"])
        self.assertIn("En Personal, pagar el seguro", said["answer"])

    def test_asking_for_this_project_is_still_asking_for_this_project(self):
        """«Qué tengo pendiente» mira el abierto; «qué tengo para hoy», todos."""
        here = self.actions.run(1, "qué tengo pendiente")
        self.assertEqual(here["acted"], "ACT_PENDING")
        self.assertNotIn("Hidrotec", here["answer"])

    def test_nothing_for_today_is_said_plainly(self):
        empty = Projects(Path(self.folder.name) / "otra")
        self.assertEqual(Actions(empty).run(1, "qué tengo para hoy")["answer"],
                         "Para hoy no tienes nada.")


class FixingTests(unittest.TestCase):
    """Corregir y quitar. Un pendiente mal dictado solo salía dándolo por hecho."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        self.which = self.projects.add_pending(1, "llamar a hidro tec")["pending"][0]["id"]

    def rows(self):
        return self.projects.pending(1)["pending"]

    def test_correcting_it_reads_the_date_the_same_way_as_dictating(self):
        out = self.projects.fix_pending(1, self.which, "llamar a Hidrotec el viernes")
        self.assertEqual(out["pending"][0]["text"], "llamar a Hidrotec")
        self.assertTrue(out["pending"][0]["due"], "«el viernes» es una fecha aquí también")

    def test_correcting_it_can_also_take_the_date_away(self):
        self.projects.fix_pending(1, self.which, "llamar a Hidrotec mañana")
        self.projects.fix_pending(1, self.which, "llamar a Hidrotec")
        self.assertEqual(self.rows()[0]["due"], "")

    def test_an_empty_correction_is_refused(self):
        with self.assertRaises(Problem):
            self.projects.fix_pending(1, self.which, "   ")
        with self.assertRaises(Problem):
            self.projects.fix_pending(1, self.which, "x" * 400)
        self.assertEqual(self.rows()[0]["text"], "llamar a hidro tec", "no se tocó")

    def test_removing_it_is_not_the_same_as_finishing_it(self):
        """Lo dado por hecho se queda guardado; lo quitado, no. Se nota al mirar."""
        other = self.projects.add_pending(1, "pagar el seguro")["pending"]
        other = [row for row in other if row["text"] == "pagar el seguro"][0]["id"]
        self.projects.finish_pending(1, other)
        self.projects.drop_pending(1, self.which)
        self.assertEqual(self.rows(), [])
        with self.projects.connection() as con:
            kept = con.execute("SELECT text FROM pending").fetchall()
        self.assertEqual([row["text"] for row in kept], ["pagar el seguro"])

    def test_it_cannot_reach_another_project(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        with self.assertRaises(Problem):
            self.projects.fix_pending(other, self.which, "lo que sea")
        with self.assertRaises(Problem):
            self.projects.drop_pending(other, self.which)
        self.assertEqual(len(self.rows()), 1)

    def test_what_is_gone_is_gone(self):
        self.projects.drop_pending(1, self.which)
        with self.assertRaises(Problem):
            self.projects.drop_pending(1, self.which)
        with self.assertRaises(Problem):
            self.projects.fix_pending(1, self.which, "ya no está")


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))

    def test_renaming_keeps_everything(self):
        self.projects.add_pending(1, "llamar a Hidrotec")
        out = self.projects.rename(1, "  Obra   Torre Norte  ")
        self.assertEqual(out["project"]["name"], "Obra Torre Norte")
        self.assertEqual(len(out["pending"]), 1)

    def test_two_projects_cannot_share_a_name(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        with self.assertRaises(Problem):
            self.projects.rename(other, "Personal")

    def test_removing_takes_everything_of_its_own(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        self.projects.add_pending(other, "llamar a Hidrotec")
        self.projects.add_note(other, "una nota")
        out = self.projects.remove(other)
        self.assertEqual([p["name"] for p in out["projects"]], ["Personal"])
        with self.projects.connection() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM pending").fetchone()[0], 0)

    def test_the_last_project_cannot_be_removed(self):
        """ALPHA sin ningún proyecto no sabría dónde escribir la siguiente nota."""
        with self.assertRaises(Problem):
            self.projects.remove(1)

    def test_after_removing_you_land_on_one_that_exists(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        self.assertEqual(self.projects.remove(other)["project"]["id"], 1)
        third = self.projects.create("Otro")["project"]["id"]
        self.assertEqual(self.projects.remove(1)["project"]["id"], third)


class ClockTests(unittest.TestCase):
    """La hora, con la misma regla que la fecha: solo si se dijo."""

    def setUp(self):
        self.today = date(2026, 12, 23)          # miércoles
        self.now = datetime(2026, 12, 23, 14, 0)

    def read(self, said):
        when, text = due(said, self.today, self.now)
        return (when.isoformat() if when else ""), text

    def test_a_day_with_an_hour_is_a_moment(self):
        self.assertEqual(self.read("llamar a Hidrotec el viernes a las 10"),
                         ("2026-12-25T10:00:00", "llamar a Hidrotec"))
        self.assertEqual(self.read("reunión el viernes a las 4 de la tarde")[0],
                         "2026-12-25T16:00:00")
        self.assertEqual(self.read("mandar el acta mañana a las 9:30")[0],
                         "2026-12-24T09:30:00")
        self.assertEqual(self.read("llamar el viernes a las 10 y media")[0],
                         "2026-12-25T10:30:00")

    def test_an_hour_alone_is_the_next_time_it_is_that_hour(self):
        self.assertEqual(self.read("llamar a Hidrotec a las 18")[0], "2026-12-23T18:00:00")
        self.assertEqual(self.read("llamar a Hidrotec a las 10")[0], "2026-12-24T10:00:00",
                         "a las 14:00, las 10 de hoy ya pasaron")

    def test_a_number_that_is_not_an_hour_is_left_alone(self):
        """«Comprar las 3 válvulas» no vence a las tres."""
        self.assertEqual(self.read("comprar las 3 válvulas"), ("", "comprar las 3 válvulas"))
        self.assertEqual(self.read("pedir las 2 bombas el viernes"),
                         ("2026-12-25", "pedir las 2 bombas"))

    def test_an_impossible_hour_is_not_an_hour(self):
        self.assertEqual(self.read("llamar a las 99")[0], "")
        self.assertEqual(self.read("llamar a las 25:00")[0], "")

    def test_the_hour_is_said_back(self):
        self.assertEqual(spoken("2026-12-25T10:00:00", self.today), "el viernes 25 de diciembre a las 10:00")
        self.assertEqual(spoken("2026-12-23T10:00:00", self.today), "hoy a las 10:00")
        self.assertEqual(spoken("2026-12-24T09:30:00", self.today), "mañana a las 09:30")
        self.assertEqual(spoken("2026-12-25", self.today), "el viernes 25 de diciembre")

    def test_a_pending_with_an_hour_still_lands_in_the_right_day(self):
        self.assertEqual(as_date("2026-12-25T10:00:00"), date(2026, 12, 25))


class RingingTests(unittest.TestCase):
    """Avisar cuando llega el momento. Una vez, y sin repetirse al recargar."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        self.projects.add_pending(1, "llamar a Hidrotec", "2026-12-23T10:00:00")
        self.projects.add_pending(1, "sin hora", "2026-12-23")

    def test_it_rings_when_the_moment_has_come(self):
        self.assertEqual(self.projects.ringing(datetime(2026, 12, 23, 9, 59)), [])
        rings = self.projects.ringing(datetime(2026, 12, 23, 10, 0))
        self.assertEqual([row["text"] for row in rings], ["llamar a Hidrotec"])
        self.assertEqual(rings[0]["when"], "hoy a las 10:00")

    def test_it_only_rings_once(self):
        which = self.projects.ringing(datetime(2026, 12, 23, 10, 0))[0]["id"]
        self.projects.rung(which)
        self.assertEqual(self.projects.ringing(datetime(2026, 12, 23, 11, 0)), [])

    def test_what_has_no_hour_never_rings(self):
        """Un día entero no es un momento: eso lo dice la agenda, no una alarma."""
        rings = self.projects.ringing(datetime(2026, 12, 23, 23, 59))
        self.assertNotIn("sin hora", [row["text"] for row in rings])

    def test_what_is_done_does_not_ring(self):
        which = self.projects.pending(1)["pending"]
        which = [row for row in which if row["text"] == "llamar a Hidrotec"][0]["id"]
        self.projects.finish_pending(1, which)
        self.assertEqual(self.projects.ringing(datetime(2026, 12, 23, 10, 0)), [])

    def test_what_was_missed_while_alpha_was_closed_still_rings(self):
        rings = self.projects.ringing(datetime(2026, 12, 26, 8, 0))
        self.assertEqual([row["text"] for row in rings], ["llamar a Hidrotec"])
        self.assertTrue(rings[0]["when"].startswith("vencido"))


class OlderDatabaseTests(unittest.TestCase):
    """Una base de la versión anterior no tiene la columna nueva, y debe abrirse igual."""

    def test_an_older_database_keeps_its_data_and_gains_the_column(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "alpha.sqlite"
            with closing(sqlite3.connect(path)) as con:
                con.executescript("""
                CREATE TABLE workspaces(id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE, notes TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT '', minutes TEXT NOT NULL DEFAULT '',
                    revision INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE pending(id INTEGER PRIMARY KEY, project INTEGER,
                    text TEXT NOT NULL, due TEXT NOT NULL DEFAULT '',
                    done TEXT NOT NULL DEFAULT '', created TEXT NOT NULL);
                INSERT INTO workspaces(id,name) VALUES(1,'Personal');
                INSERT INTO pending(project,text,created) VALUES(1,'de la versión anterior','x');
                """)
                con.commit()
            projects = Projects(Path(folder))
            self.assertEqual([row["text"] for row in projects.pending(1)["pending"]],
                             ["de la versión anterior"])
            projects.add_pending(1, "con hora", "2026-12-23T10:00:00")
            self.assertEqual(len(projects.ringing(datetime(2026, 12, 23, 10, 0))), 1)
