"""Lo que falló y por qué, para poder contarlo.

Va en test_fails y no en test_blackbox porque ahí vive el contrato
HTTP, que no tiene nada que ver: lo aplasté una vez por suponer que
el nombre estaba libre.

La bitácora guarda qué se hizo y cómo acabó, sin contenido. El motivo de un
fallo —«Whisper no pudo abrir el modelo local»— vivía solo en la pantalla y se
perdía en cuanto seguías trabajando, así que arreglar algo exigía pedirte
capturas. Esto lo guarda, unido a la bitácora por el run_id.
"""

import unittest

from motor import blackbox


class NoteTests(unittest.TestCase):

    def setUp(self):
        blackbox.forget()
        self.addCleanup(blackbox.forget)

    def test_a_failure_keeps_its_reason(self):
        blackbox.note("a" * 32, "dictate", "VOICE_MODEL", "Whisper no pudo abrir.", 502)
        self.assertEqual(blackbox.recent()[0]["why"], "Whisper no pudo abrir.")

    def test_it_keeps_the_run_id_that_joins_the_log(self):
        blackbox.note("b" * 32, "dictate", "X", "y", 500)
        self.assertEqual(blackbox.recent()[0]["run_id"], "b" * 32)

    def test_the_newest_comes_first(self):
        blackbox.note("1", "a", "A", "vieja")
        blackbox.note("2", "b", "B", "nueva")
        self.assertEqual(blackbox.recent()[0]["why"], "nueva")

    def test_it_does_not_grow_without_end(self):
        for n in range(blackbox.KEEP + 25):
            blackbox.note(str(n), "a", "A", str(n))
        self.assertEqual(len(blackbox.recent()), blackbox.KEEP)

    def test_a_huge_reason_is_cut(self):
        blackbox.note("1", "a", "A", "x" * 5000)
        self.assertLessEqual(len(blackbox.recent()[0]["why"]), blackbox.WHY)

    def test_line_breaks_do_not_survive(self):
        # Un motivo de varias líneas rompe la lectura del archivo.
        blackbox.note("1", "a", "A", "arriba\nabajo")
        self.assertEqual(blackbox.recent()[0]["why"], "arriba abajo")


class ReportTests(unittest.TestCase):

    def setUp(self):
        blackbox.forget()
        self.addCleanup(blackbox.forget)

    def _app(self):
        import tempfile
        from pathlib import Path
        from motor.projects import Projects
        from motor.services import Assistant, Engines
        return Assistant(Projects(Path(tempfile.mkdtemp())),
                         Engines(*([lambda *a, **k: {}] * 9)))

    def test_the_report_carries_the_failures(self):
        blackbox.note("c" * 32, "dictate", "VOICE_MODEL", "no abrió", 502)
        self.assertEqual(self._app().blackbox()["fails"][0]["code"], "VOICE_MODEL")

    def test_it_says_which_alpha_it_is(self):
        from motor import VERSION
        self.assertEqual(self._app().blackbox()["version"], VERSION)

    def test_an_engine_that_blows_up_does_not_blow_up_the_report(self):
        # El informe se pide justo cuando algo va mal: no puede caerse también.
        from motor.services import Assistant, Engines
        import tempfile
        from pathlib import Path
        from motor.projects import Projects

        def boom(*a, **k):
            raise RuntimeError("Ollama no responde")

        app = Assistant(Projects(Path(tempfile.mkdtemp())),
                        Engines(boom, *([lambda *a, **k: {}] * 8)))
        self.assertIn("Ollama no responde", app.blackbox()["equipo"]["error"])

    def test_it_does_not_say_where_alpha_lives(self):
        self.assertNotIn("path", self._app().blackbox()["equipo"])


class NoFileIsOverwrittenTests(unittest.TestCase):
    """Escribí un archivo de pruebas con `cat >` dando por hecho que el nombre
    estaba libre. No lo estaba: tests/test_blackbox.py tenía 46 pruebas del
    contrato HTTP y las borré de un golpe. Todo seguía en verde, porque las
    pruebas que vigilan no estaban. Esto comprueba que siguen ahí.
    """

    def test_the_http_contract_tests_are_still_there(self):
        import unittest as ut
        import tests.test_blackbox as contrato
        cuantas = ut.defaultTestLoader.loadTestsFromModule(contrato).countTestCases()
        self.assertGreater(cuantas, 30,
                           "test_blackbox.py tenía 46 pruebas; ahora tiene "
                           + str(cuantas))

    def test_the_two_files_test_different_things(self):
        import tests.test_blackbox as contrato
        self.assertIn("HTTP", (contrato.__doc__ or ""),
                      "test_blackbox.py es el contrato HTTP, no los fallos")


class OneFileTests(unittest.TestCase):
    """Dos botones para «mándame lo que ha pasado» obligan a acertar cuál.

    El usuario mandó el otro: la bitácora, sin los motivos, y con 100 eventos
    —tres minutos— en los que justamente no había fallado nada.
    """

    def _app(self):
        import tempfile
        from pathlib import Path
        from motor.projects import Projects
        from motor.services import Assistant, Engines
        return Assistant(Projects(Path(tempfile.mkdtemp())),
                         Engines(*([lambda *a, **k: {}] * 9)))

    class FakeAudit:
        def __init__(self, limit_seen):
            self.limit_seen = limit_seen

        def report(self, limit=100, exclude=None):
            self.limit_seen.append(limit)
            return {"verified": True, "count": 2682, "unfinished": [],
                    "events": [{"action": "say", "phase": "OK"}]}

    def test_the_log_travels_inside_the_report(self):
        visto = []
        out = self._app().blackbox(self.FakeAudit(visto))
        self.assertEqual(out["bitacora"]["count"], 2682)

    def test_it_asks_for_more_than_three_minutes_of_log(self):
        visto = []
        self._app().blackbox(self.FakeAudit(visto))
        self.assertGreaterEqual(visto[0], 1000,
                                "con 100 eventos lo que falla queda fuera")

    def test_a_broken_log_does_not_break_the_report(self):
        class Rota:
            def report(self, **k):
                raise RuntimeError("cadena rota")

        out = self._app().blackbox(Rota())
        self.assertIn("cadena rota", out["bitacora"]["error"])
        self.assertIn("version", out, "el informe se cayó con la bitácora")

    def test_without_a_log_the_report_still_works(self):
        self.assertIn("fails", self._app().blackbox())
