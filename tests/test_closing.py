"""Cerrar una reunión: acta, pendientes y correo de una vez.

Hasta hoy eran cuatro botones —generar acta, sacar pendientes, aceptar cada uno,
ir a Redactar y escribir el encargo— y cada uno había que pedirlo. Las piezas
estaban todas; lo que faltaba era que alguien las encadenara.

Lo que se prueba aquí, sobre todo, es lo que NO debe pasar: que se mande el
correo, que se pise un acta escrita a mano, o que entre en los pendientes algo
que el acta no dice.
"""
import json
import tempfile
import unittest
from pathlib import Path

from motor.contracts import Problem
from motor.projects import Projects
from motor.services import Assistant

ACTA = """ACUERDOS
Se acuerda revisar el caudal del VEX-03 antes del viernes.
PENDIENTES
Confirmar el plazo de los filtros.
"""


class ClosingTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        self.asked = []

        app = Assistant.__new__(Assistant)
        app.projects = self.projects
        app.memory = type("M", (), {"search": lambda *a, **k: []})()

        def complete(model, system, prompt, tokens=0):
            self.asked.append(system[:40])
            # El acta, las tareas y el correo salen de la misma función: se
            # distingue por lo que se le pide.
            if "acta técnica" in system:
                return ACTA, 0.1
            if "queda por hacer" in system:
                return "Confirmar el plazo de los filtros.", 0.1
            return "Asunto: Seguimiento\n\nBuenos días.", 0.1

        app.engines = type("E", (), {"complete": staticmethod(complete)})()
        self.app = app

    def write(self, source="", minutes="", pid=1):
        now = self.projects.open(pid)["project"]
        self.projects.save({"id": pid, "revision": now["revision"],
                            "notes": now["notes"], "source": source,
                            "minutes": minutes})

    def close(self, pid=1):
        return self.app.close_meeting({"id": pid, "model": "qwen3:8b"})

    # ───── Lo que hace ─────

    def test_one_call_leaves_minutes_pendings_and_a_draft(self):
        self.write(source="Buenos días. Hay que revisar el VEX-03.")
        out = self.close()
        self.assertIn("ACUERDOS", out["minutes"])
        self.assertEqual([t["text"] for t in out["pending"]],
                         ["Confirmar el plazo de los filtros"])
        self.assertIn("Seguimiento", out["draft"])

    def test_the_pendings_are_saved_not_proposed(self):
        # Proponer es volver a pedirle al usuario que haga el trabajo.
        self.write(source="Hay que revisar el VEX-03.")
        self.close()
        saved = self.projects.open(1)["pending"]
        self.assertEqual([p["text"] for p in saved],
                         ["Confirmar el plazo de los filtros"])

    def test_the_meeting_is_filed_and_the_panel_left_clean(self):
        self.write(source="Buenos días, empezamos la semanal de obra.")
        out = self.close()
        self.assertEqual(out["project"]["project"]["source"], "")
        self.assertEqual(out["project"]["project"]["minutes"], "")
        self.assertEqual(len(out["project"]["meetings"]), 1)

    def test_the_draft_waits_in_redactar(self):
        # Hablando, ALPHA dice «te lo he dejado en Redactar»: tiene que estar.
        self.write(source="Hay que revisar el VEX-03.")
        self.close()
        kept = json.loads(self.projects.setting("last_letter"))
        self.assertIn("Seguimiento", kept["draft"])

    # ───── Lo que no hace ─────

    def test_it_never_sends_anything(self):
        # No se negocia: ALPHA redacta, tú mandas. Si algún día aparece aquí
        # algo que envíe, esta prueba tiene que caerse.
        source = Path(self.app.close_meeting.__code__.co_filename).read_text(encoding="utf-8")
        body = source[source.index("def close_meeting"):source.index("def _meeting_title")]
        for verb in ("smtplib", "sendmail", "send(", "mailto"):
            self.assertNotIn(verb, body, "cerrar una reunión no manda nada")

    def test_minutes_you_wrote_by_hand_are_respected(self):
        # Generar otra encima sería tirar su trabajo para poner el de un 8B.
        mine = "ACUERDOS\nEsto lo escribí yo y vale lo que vale."
        self.write(source="la transcripción", minutes=mine)
        out = self.close()
        self.assertEqual(out["minutes"], mine)
        self.assertTrue(out["written_by_you"])
        self.assertNotIn("acta técnica", " ".join(self.asked),
                         "pidió un acta nueva teniendo la tuya")

    def test_nothing_the_minutes_do_not_say_becomes_a_pending(self):
        def invents(model, system, prompt, tokens=0):
            if "acta técnica" in system:
                return ACTA, 0.1
            if "queda por hacer" in system:
                return "Pagar la factura de Endesa antes del 31.", 0.1
            return "Asunto: x", 0.1

        self.app.engines = type("E", (), {"complete": staticmethod(invents)})()
        self.write(source="Hay que revisar el VEX-03.")
        out = self.close()
        self.assertEqual(out["pending"], [], "entró un pendiente inventado")
        self.assertEqual(self.projects.open(1)["pending"], [])

    def test_with_no_meeting_open_it_says_so(self):
        with self.assertRaises(Problem) as caught:
            self.close()
        self.assertIn("ninguna reunion abierta", str(caught.exception).lower())

    def test_a_letter_that_fails_does_not_lose_the_minutes(self):
        def breaks(model, system, prompt, tokens=0):
            if "acta técnica" in system:
                return ACTA, 0.1
            if "queda por hacer" in system:
                return "Confirmar el plazo de los filtros.", 0.1
            raise Problem("El modelo no contesta.")

        self.app.engines = type("E", (), {"complete": staticmethod(breaks)})()
        self.write(source="Hay que revisar el VEX-03.")
        out = self.close()
        self.assertIn("ACUERDOS", out["minutes"])
        self.assertTrue(out["trouble"], "no dice que el correo no salió")
        self.assertEqual(len(self.projects.open(1)["pending"]), 1)
