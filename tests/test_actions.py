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

    def test_an_answer_can_always_be_read_aloud(self):
        """Sin tablas ni listas: lo que ALPHA conteste se dice de una vez."""
        self.run_("apunta pedir cotización a Hidrotec")
        answer = self.run_("léeme las notas")["answer"]
        self.assertNotIn("\n", answer)
        self.assertIn("pedir cotización a Hidrotec", answer)

    def test_alpha_can_say_what_it_understands(self):
        """Con una lista cerrada de órdenes, poder preguntarla no es un adorno.

        Antes esta prueba exigía que la respuesta recitara «busco», «repito» y
        «proyecto». Eso llenó la frase: 338 caracteres, 23 segundos hablados.
        Ahora dice los grupos y el detalle se pide, así que lo que se comprueba
        es que los nombre y que ofrezca contarlos.
        """
        answer = self.actions.run(self.pid, "qué puedes hacer")["answer"].lower()
        for group in ("notas", "pendientes", "escribir", "pc", "fuera"):
            self.assertIn(group, answer, "no nombra " + group)
        self.assertIn("pregúntame", answer, "no ofrece contar el detalle")

    def test_asking_for_one_group_gives_its_detail(self):
        answer = self.actions.run(self.pid, "qué haces con las notas")["answer"].lower()
        self.assertIn("acta", answer)
        self.assertNotIn("cinco cosas", answer, "volvió a dar los grupos")

    def test_repeating_says_the_last_answer_again(self):
        done = self.actions.run(self.pid, "repite", last="Estás en Torre Norte.")
        self.assertEqual((done["acted"], done["answer"]), ("ACT_REPEAT", "Estás en Torre Norte."))
        self.assertIn("Todavía no", self.actions.run(self.pid, "repite")["answer"])

    def test_a_dictated_note_reaches_the_project(self):
        done = self.run_("apunta que hay que revisar el VEX-03 el lunes")
        self.assertEqual(done["acted"], "ACT_NOTE")
        entries = self.projects.open(self.pid)["entries"]
        self.assertEqual([row["text"] for row in entries],
                         ["hay que revisar el VEX-03 el lunes"])
        self.assertEqual(done["entries"], entries)

    def test_a_dictated_note_does_not_touch_what_you_are_writing(self):
        """Antes se pegaba a las notas del proyecto y les subía la revisión, así que
        la ventana tenía que ponerse al día para que su guardado no chocara."""
        before = self.projects.open(self.pid)["project"]
        self.run_("apunta que hay que revisar el VEX-03")
        after = self.projects.open(self.pid)["project"]
        self.assertEqual((after["notes"], after["revision"]),
                         (before["notes"], before["revision"]))

    def test_notes_are_read_back(self):
        self.assertIn("todavía no tiene apuntes", self.run_("léeme las notas")["answer"])
        self.run_("apunta pedir cotización")
        self.assertIn("pedir cotización", self.run_("léeme las notas")["answer"])

    def test_only_the_newest_notes_are_read_aloud(self):
        for number in range(12):
            self.run_(f"apunta nota número {number}")
        answer = self.run_("léeme las notas")["answer"]
        self.assertIn("Tienes 12 apuntes", answer)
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
