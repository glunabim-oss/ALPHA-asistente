"""Las reuniones guardadas. Antes solo cabía una por proyecto y la siguiente la borraba.

Lo que se prueba aquí es que guardar una reunión no pierde nada y que volver a
guardarla no deja dos actas de la misma reunión.
"""
import tempfile
import unittest
from datetime import date
from pathlib import Path

from motor.contracts import Problem
from motor.pending import told
from motor.projects import Projects

ACTA = """ACUERDOS
[00:02:14] Se acuerda revisar el caudal del VEX-03 antes del viernes.
PENDIENTES
Confirmar el plazo de los filtros."""


class KeepingTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))

    def write(self, source="", minutes="", pid=1):
        # Guardar una reunión también sube la revisión, así que se lee, no se cuenta.
        now = self.projects.open(pid)["project"]
        self.projects.save({"id": pid, "revision": now["revision"], "notes": now["notes"],
                            "source": source, "minutes": minutes})

    def test_a_saved_meeting_leaves_the_panel_clean_and_keeps_everything(self):
        self.write(source="la transcripción", minutes=ACTA)
        out = self.projects.keep_meeting(1, "Semanal de obra")
        self.assertEqual((out["project"]["source"], out["project"]["minutes"]), ("", ""))
        self.assertEqual([m["title"] for m in out["meetings"]], ["Semanal de obra"])
        kept = self.projects.meeting(1, out["meetings"][0]["id"])["meeting"]
        self.assertEqual(kept["minutes"], ACTA)
        self.assertEqual(kept["source"], "la transcripción")

    def test_without_a_name_it_is_called_by_its_first_real_line(self):
        """Y no por su encabezado: dos reuniones llamadas «ACUERDOS» no se distinguen."""
        self.write(minutes=ACTA)
        out = self.projects.keep_meeting(1)
        self.assertEqual(out["meetings"][0]["title"],
                         "Se acuerda revisar el caudal del VEX-03 antes del viernes.")

    def test_saving_an_open_one_again_updates_it_and_does_not_duplicate(self):
        """Dos actas de la misma reunión son memoria que miente."""
        self.write(minutes=ACTA)
        which = self.projects.keep_meeting(1, "Semanal")["meetings"][0]["id"]
        self.write(minutes=ACTA + "\nSe añade un acuerdo.")
        out = self.projects.keep_meeting(1, "", which)
        self.assertEqual(len(out["meetings"]), 1, "sigue habiendo una sola")
        self.assertEqual(out["meetings"][0]["title"], "Semanal",
                         "y conserva el nombre que le pusiste")
        self.assertIn("Se añade un acuerdo",
                      self.projects.meeting(1, which)["meeting"]["minutes"])

    def test_the_newest_is_first(self):
        for name in ("primera", "segunda", "tercera"):
            self.write(minutes=name)
            self.projects.keep_meeting(1, name)
        self.assertEqual([m["title"] for m in self.projects.meetings(1)["meetings"]],
                         ["tercera", "segunda", "primera"])

    def test_each_project_keeps_its_own(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        self.write(minutes=ACTA)
        self.projects.keep_meeting(1, "la de Personal")
        self.assertEqual(self.projects.meetings(other)["meetings"], [])
        with self.assertRaises(Problem):
            self.projects.meeting(other, 1)

    def test_saving_nothing_is_refused(self):
        with self.assertRaises(Problem):
            self.projects.keep_meeting(1)

    def test_updating_one_that_is_gone_is_refused(self):
        self.write(minutes=ACTA)
        with self.assertRaises(Problem):
            self.projects.keep_meeting(1, "x", 999)

    def test_the_day_is_said_the_way_it_is_said(self):
        self.write(minutes=ACTA)
        self.assertEqual(self.projects.keep_meeting(1)["meetings"][0]["day"], "hoy")
        self.assertEqual(told("2026-12-22T09:00:00", date(2026, 12, 23)), "ayer")
        self.assertEqual(told("2026-12-21T09:00:00", date(2026, 12, 23)),
                         "el lunes 21 de diciembre")
        self.assertEqual(told("no es una fecha"), "")

    def test_a_saved_meeting_can_be_found_later(self):
        """Para eso se guardan: lo de hace tres semanas también se busca."""
        self.write(minutes="Se aprueba el cambio de filtros de la planta tercera.")
        self.projects.keep_meeting(1, "Semanal de obra")
        from motor.memory import Memory
        found = Memory(self.projects).search("filtros")
        self.assertTrue(found)
        self.assertEqual(found[0]["where"], "la reunión «Semanal de obra»")
        self.assertEqual(found[0]["stamp"], "hoy")

    def test_a_saved_meeting_can_be_removed(self):
        self.write(minutes=ACTA)
        which = self.projects.keep_meeting(1, "Semanal")["meetings"][0]["id"]
        self.assertEqual(self.projects.drop_meeting(1, which)["meetings"], [])
        with self.assertRaises(Problem):
            self.projects.drop_meeting(1, which)

    def test_removing_one_cannot_reach_another_project(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        self.write(minutes=ACTA)
        which = self.projects.keep_meeting(1, "la de Personal")["meetings"][0]["id"]
        with self.assertRaises(Problem):
            self.projects.drop_meeting(other, which)
        self.assertEqual(len(self.projects.meetings(1)["meetings"]), 1)
