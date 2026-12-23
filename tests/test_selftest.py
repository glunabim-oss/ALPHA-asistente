"""La comprobación entera, en la máquina de verdad.

ALPHA se escribe en Linux y corre en Windows: PowerShell, las teclas del
sistema, CUDA, Whisper y el motor de voz no se pueden ejecutar donde se
escriben. El resultado fue que los fallos los encontraba el usuario, de uno en
uno, usándolo. Esto los encuentra todos de una pasada.

Lo que se vigila aquí no es que las comprobaciones pasen —aquí no pueden— sino
que la pasada se porte: que ninguna tumbe a las demás, que el informe salga
igual, y que un fallo se cuente como fallo.
"""

import unittest
from unittest import mock

from motor import selftest


class RunTests(unittest.TestCase):

    def test_a_check_that_blows_up_is_a_failure_not_a_crash(self):
        def revienta():
            raise RuntimeError("se rompió")
        out = selftest.run("algo", revienta)
        self.assertFalse(out.ok)
        self.assertIn("se rompió", out.detail)

    def test_the_kind_of_error_is_part_of_the_clue(self):
        def revienta():
            raise ValueError("ruta mala")
        self.assertIn("ValueError", selftest.run("algo", revienta).detail)

    def test_a_written_refusal_is_not_dressed_up(self):
        from motor.contracts import Problem

        def niega():
            raise Problem("Esto solo funciona en Windows.", "ONLY_WINDOWS", 501)
        out = selftest.run("algo", niega)
        self.assertEqual(out.detail, "Esto solo funciona en Windows.")

    def test_it_times_each_one(self):
        out = selftest.run("algo", lambda: (True, ""))
        self.assertGreaterEqual(out.seconds, 0)


class EverythingTests(unittest.TestCase):

    def test_one_failure_does_not_stop_the_rest(self):
        # Es la razón de ser de esto: un fallo tapado por el anterior es el
        # motivo de que encontrar cuatro cosas lleve un día.
        hechas = []

        def falla():
            hechas.append("falla")
            raise RuntimeError("no")

        def va():
            hechas.append("va")
            return True, ""

        with mock.patch.object(selftest, "CHECKS",
                               (("uno", falla), ("dos", va), ("tres", va))):
            out = selftest.everything()
        self.assertEqual(hechas, ["falla", "va", "va"])
        self.assertEqual([c.ok for c in out], [False, True, True])

    def test_every_check_has_a_name_and_something_to_run(self):
        for name, work in selftest.CHECKS:
            self.assertTrue(name and callable(work), name)

    def test_the_windows_only_paths_are_all_covered(self):
        # Las que no se pueden probar donde se escribe ALPHA. Si alguna se cae
        # de la lista, vuelve a hacer falta que el usuario la encuentre.
        nombres = " ".join(n for n, _ in selftest.CHECKS).lower()
        for falta in ("captura", "tecla", "oido", "voz", "pantalla", "modelo"):
            self.assertIn(falta, nombres)


class ReportTests(unittest.TestCase):

    def _checks(self):
        return [selftest.Check("va", True, "de lujo"),
                selftest.Check("no va", False, "se rompió")]

    def test_the_report_says_how_many_went_well(self):
        self.assertIn("1 de 2 bien", selftest.as_text(self._checks()))

    def test_what_fails_is_listed_apart(self):
        # Para no tener que leer veinte líneas buscando el que importa.
        text = selftest.as_text(self._checks())
        self.assertIn("Lo que no funciona", text)
        self.assertIn("no va: se rompió", text)

    def test_with_everything_fine_there_is_no_list_of_failures(self):
        text = selftest.as_text([selftest.Check("va", True, "")])
        self.assertNotIn("Lo que no funciona", text)

    def test_a_check_turns_into_something_sendable(self):
        row = selftest.Check("va", True, "x" * 900, 1.26).as_dict()
        self.assertEqual(row["segundos"], 1.3)
        self.assertLessEqual(len(row["detalle"]), 400)
