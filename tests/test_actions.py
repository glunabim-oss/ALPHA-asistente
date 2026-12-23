"""Lo que ALPHA hace al oír una orden. Con proyectos de verdad, en una carpeta temporal."""
import tempfile
import unittest
from pathlib import Path

from motor.actions import Actions
from motor.projects import Projects


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        self.actions = Actions(self.projects)
        self.pid = 1          # «Personal», el proyecto que ALPHA crea solo

    def run_(self, heard):
        return self.actions.run(self.pid, heard)

    def test_conversation_is_left_alone(self):
        """Si no es una orden, aquí no se decide nada: contesta el modelo."""
        self.assertIsNone(self.run_("qué tal va el día"))

    def test_a_conversion_can_be_read_aloud(self):
        """Sin tablas ni fórmulas: una frase con el número y su unidad."""
        done = self.run_("cuántos metros cúbicos por hora son 500 CFM")
        self.assertEqual(done["acted"], "ACT_CONVERT")
        self.assertIn("849,51 metros cúbicos por hora", done["answer"])
        self.assertNotIn("\n", done["answer"])

    def test_conversions_both_ways(self):
        self.assertIn("849,51", self.run_("cuántos metros cúbicos por hora son 500 CFM")["answer"])
        self.assertIn("50,99", self.run_("500 pascales cuántos milímetros de columna "
                                         "de agua son")["answer"])

    def test_alpha_can_say_what_it_understands(self):
        """Con una lista cerrada de órdenes, poder preguntarla no es un adorno."""
        answer = self.actions.run(self.pid, "qué puedes hacer")["answer"]
        for word in ("Convierto", "nota", "notas", "proyecto"):
            self.assertIn(word, answer)

    def test_repeating_says_the_last_answer_again(self):
        done = self.actions.run(self.pid, "repite", last="Son 849,51 metros cúbicos por hora.")
        self.assertEqual((done["acted"], done["answer"]),
                         ("ACT_REPEAT", "Son 849,51 metros cúbicos por hora."))
        self.assertIn("Todavía no", self.actions.run(self.pid, "repite")["answer"])

    def test_a_dictated_note_reaches_the_project(self):
        done = self.run_("apunta que hay que revisar el VEX-03 el lunes")
        self.assertEqual(done["acted"], "ACT_NOTE")
        notes = self.projects.open(self.pid)["project"]["notes"]
        self.assertIn("revisar el VEX-03 el lunes", notes)
        # La ventana abierta necesita la revisión nueva, o su próximo guardado chocará.
        self.assertEqual(done["revision"], self.projects.open(self.pid)["project"]["revision"])
        self.assertEqual(done["notes"], notes)

    def test_notes_are_read_back(self):
        self.assertIn("todavía no tiene notas", self.run_("léeme las notas")["answer"])
        self.run_("apunta pedir cotización")
        self.assertIn("pedir cotización", self.run_("léeme las notas")["answer"])

    def test_only_the_last_notes_are_read_aloud(self):
        for number in range(12):
            self.run_(f"apunta nota número {number}")
        answer = self.run_("léeme las notas")["answer"]
        self.assertIn("Tienes 12 notas", answer)
        self.assertIn("Y 4 anteriores", answer)
        self.assertNotIn("número 3 ", answer)

    def test_which_project_is_open(self):
        self.projects.create("Torre Norte")
        answer = self.run_("en qué proyecto estoy")["answer"]
        self.assertIn("Personal", answer)
        self.assertIn("Torre Norte", answer)

    def test_a_project_opens_only_by_its_own_name(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        done = self.run_("abre el proyecto Torre Norte")
        self.assertEqual((done["acted"], done["project"]), ("ACT_PROJECT", other))
        self.assertNotIn("project", self.run_("abre el proyecto Personal2"))

    def test_a_name_half_heard_lists_instead_of_guessing(self):
        """Antes abrir el proyecto equivocado que acertar por aproximación."""
        self.projects.create("Torre Norte")
        done = self.run_("abre el proyecto Torre Sur")
        self.assertEqual(done["acted"], "ACT_ASKED")
        self.assertIn("Torre Norte", done["answer"])
        self.assertNotIn("project", done)

    def test_deleting_and_closing_are_not_accepted_by_voice(self):
        done = self.run_("borra la conversación")
        self.assertEqual(done["acted"], "ACT_REFUSED")
        self.assertIn("botones", done["answer"])

    def test_an_order_that_fails_is_answered_not_crashed(self):
        """Un proyecto que ya no existe se cuenta hablando, no revienta el turno."""
        done = Actions(self.projects).run(999, "apunta algo")
        self.assertEqual(done["acted"], "ACT_REFUSED")
        self.assertTrue(done["answer"])


if __name__ == "__main__":
    unittest.main()
