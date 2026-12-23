"""La tecla que llama a ALPHA desde donde estés.

Hasta ahora ALPHA era una ventana que abrías. Esto es lo que separa un
asistente de un programa: lo llamas con Revit delante, sin soltar el ratón.

Lo que se vigila: que la combinación salga de una tabla cerrada, que fuera de
Windows lo diga en vez de fingir, y que el sondeo de la ventana no llene la caja
negra de latidos.
"""

import shutil
import tempfile
import threading
import unittest
from unittest import mock
from pathlib import Path

from motor import hotkey
from motor.audit import Audit
from motor.contracts import Problem
from motor.harness import Harness
from motor.projects import Projects
from motor.services import Assistant, Engines


class ComboTests(unittest.TestCase):
    def test_the_list_is_closed(self):
        # Registrar cualquier tecla que alguien escriba es pedirle a Windows que
        # secuestre, por ejemplo, Ctrl+C para todo el sistema.
        self.assertIn(hotkey.DEFAULT, hotkey.COMBOS)
        for combo in hotkey.COMBOS:
            self.assertRegex(combo, r"^[a-z+]+$", combo)

    def test_each_one_is_written_so_you_can_read_it(self):
        self.assertEqual(hotkey.said("ctrl+alt+espacio"), "Ctrl + Alt + Espacio")
        self.assertEqual(hotkey.said("alt+espacio"), "Alt + Espacio")

    def test_one_it_does_not_know_falls_back_to_the_default_wording(self):
        self.assertEqual(hotkey.said("ctrl+q"), hotkey.said(hotkey.DEFAULT))

    def test_holding_it_down_does_not_fire_a_thousand_times(self):
        self.assertTrue(hotkey.MOD_NOREPEAT & 0x4000)


class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(hotkey.STATE.update, dict(hotkey.STATE))

    def test_a_thread_that_never_registers_is_not_taken_as_good(self):
        # Esto fue un fallo de verdad: daba por buena la falta de queja y decía
        # que la tecla estaba puesta cuando el hilo se había caído antes de
        # llegar a registrarla.
        #
        # Antes esta prueba llamaba a listen() a pelo y daba por hecho que
        # estábamos fuera de Windows. En un Windows de verdad la tecla SÍ se
        # registra, así que solo pasaba por el sistema en el que corría. Ahora
        # se finge el hilo que no llega a registrar, y la regla se comprueba en
        # cualquier sistema.
        def nunca_registra(mods, key, on_press, ready, got):
            ready.set()                    # Arranco, pero no registro.

        with mock.patch.object(hotkey, "_loop", nunca_registra):
            self.assertFalse(hotkey.listen(lambda: None))
        self.assertFalse(hotkey.state()["on"])
        self.assertTrue(hotkey.state()["why"], "se calló el motivo")

    def test_a_thread_that_does_register_is_believed(self):
        # El hilo se queda vivo, como el de verdad esperando mensajes: «on» mira
        # si sigue en pie, no solo si listen() dijo que si.
        suelta = threading.Event()
        self.addCleanup(suelta.set)

        def si_registra(mods, key, on_press, ready, got):
            got.set()
            ready.set()
            suelta.wait(timeout=10)

        with mock.patch.object(hotkey, "_loop", si_registra):
            self.assertTrue(hotkey.listen(lambda: None))
        self.assertTrue(hotkey.state()["on"])
        self.addCleanup(hotkey.STATE.update, thread=None, id=0)

    def test_a_combo_it_does_not_know_is_refused(self):
        self.assertFalse(hotkey.listen(lambda: None, "ctrl+q"))
        self.assertIn("No conozco", hotkey.state()["why"])

    def test_releasing_nothing_is_not_an_error(self):
        hotkey.STATE.update(thread=None, id=0)
        self.assertFalse(hotkey.stop())


class CalledTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(hotkey.CALLED.update, dict(hotkey.CALLED))
        hotkey.CALLED["at"] = 0.0

    def test_nobody_called(self):
        self.assertEqual(hotkey.answered(), {"called": False})

    def test_a_press_is_answered_once(self):
        hotkey.summon()
        self.assertTrue(hotkey.answered()["called"])
        self.assertFalse(hotkey.answered()["called"],
                         "la misma pulsación abriría la conversación dos veces")


class QuietTests(unittest.TestCase):
    """El sondeo no deja rastro; la pulsación sí, y la anota quien la causó."""

    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.projects = Projects(root)
        self.audit = Audit(root)
        engines = Engines(*([lambda *a, **k: {}] * 9))
        self.harness = Harness(Assistant(self.projects, engines), self.audit)

    # La bitácora exige un identificador de 32 hexadecimales: es parte de su
    # contrato, no una formalidad.
    RUN = "a" * 32

    def _events(self):
        return self.audit.report()["events"]

    def test_asking_whether_you_called_writes_nothing(self):
        # Cada segundo y medio, todo el día: la caja negra se llenaría de
        # latidos y la medición diría que ALPHA se pasa el día preguntando.
        before = len(self._events())
        for _ in range(5):
            self.harness.run(self.RUN, "called", 2, lambda n: b"{}")
        self.assertEqual(len(self._events()), before,
                         "el sondeo dejó rastro en la caja negra")

    def test_every_other_route_still_leaves_a_trace(self):
        before = len(self._events())
        self.harness.run(self.RUN, "noticed", 2, lambda n: b"{}")
        self.assertGreater(len(self._events()), before,
                           "callar una ruta no puede callarlas todas")

    def test_only_the_two_polls_are_quiet(self):
        # Las dos son sondeos de la ventana, y lo que vigilan sí queda anotado:
        # la pulsación de la tecla y la descarga. Una ruta callada de más es un
        # hueco en la caja negra, así que esta lista se amplía a conciencia.
        quiet = sorted(name for name, tool in self.harness.tools.items() if tool.quiet)
        self.assertEqual(quiet, ["called", "ear_pull_state", "pull_state"],
                         "una ruta callada de más es un hueco en la caja negra")


class SettingTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.projects = Projects(root)
        self.app = Assistant(self.projects,
                             Engines(*([lambda *a, **k: {}] * 9)))

    def test_it_refuses_a_combo_it_does_not_know(self):
        with self.assertRaises(Problem) as caught:
            self.app.set_hotkey("ctrl+q", True)
        self.assertEqual(caught.exception.code, "HOTKEY_UNKNOWN")

    def test_what_you_choose_is_kept(self):
        self.app.set_hotkey("ctrl+alt+a", True)
        self.assertEqual(self.projects.setting("hotkey"), "ctrl+alt+a")
        self.assertEqual(self.projects.setting("hotkey_on"), "si")

    def test_turning_it_off_is_kept_too(self):
        self.app.set_hotkey("ctrl+alt+a", False)
        self.assertEqual(self.projects.setting("hotkey_on"), "no")


class TakesAFreeKeyTests(unittest.TestCase):
    """Que una tecla esté cogida no es una noticia: es una condición.

    En MOONBIM la de fábrica la tenía otro programa. ALPHA se rindió, se lo
    contó al usuario, el usuario se lo contó a Claude y Claude le dijo que
    eligiera otra en Equipo. Tres pasos para algo que la máquina hace sola.
    """

    def setUp(self):
        hotkey.STATE.update(thread=None, combo="", why="", moved="")
        self.addCleanup(hotkey.stop)
        self.addCleanup(hotkey.STATE.update, thread=None, combo="", why="", moved="")

    def _only(self, free):
        """Finge que solo una combinación está libre."""
        real = hotkey.listen

        def fake(on_press, combo=hotkey.DEFAULT):
            if combo != free:
                hotkey.STATE["why"] = "Esa combinación ya la usa otro programa."
                return False
            hotkey.STATE.update(combo=combo, why="")
            return True

        hotkey.listen = fake
        self.addCleanup(setattr, hotkey, "listen", real)

    def test_it_takes_the_next_free_one_and_says_which(self):
        self._only("alt+espacio")
        self.assertTrue(hotkey.listen_anywhere(lambda: None))
        self.assertEqual(hotkey.STATE["combo"], "alt+espacio")
        self.assertEqual(hotkey.STATE["moved"], hotkey.said(hotkey.DEFAULT),
                         "no dice cuál no se pudo")

    def test_the_one_you_asked_for_is_tried_first(self):
        self._only(hotkey.DEFAULT)
        self.assertTrue(hotkey.listen_anywhere(lambda: None))
        self.assertEqual(hotkey.STATE["combo"], hotkey.DEFAULT)
        self.assertEqual(hotkey.STATE["moved"], "",
                         "no se movió, así que no debe avisar de nada")

    def test_with_all_four_taken_it_says_so_once(self):
        self._only("ninguna")
        self.assertFalse(hotkey.listen_anywhere(lambda: None))
        self.assertIn("cuatro", hotkey.STATE["why"])
        self.assertEqual(hotkey.STATE["moved"], "")

    def test_it_never_invents_a_combination(self):
        # El catálogo es cerrado: nada de probar teclas que ALPHA no ofrece.
        probadas = []
        real = hotkey.listen

        def fake(on_press, combo=hotkey.DEFAULT):
            probadas.append(combo)
            return False

        hotkey.listen = fake
        self.addCleanup(setattr, hotkey, "listen", real)
        hotkey.listen_anywhere(lambda: None)
        self.assertEqual(sorted(set(probadas)), sorted(hotkey.COMBOS))
