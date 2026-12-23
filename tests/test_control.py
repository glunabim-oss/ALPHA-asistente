"""Mandar en el PC. Lo que se vigila: que ALPHA no ejecute texto.

Cada orden es una función con nombre. Lo único que viene de la frase es CUÁL de
ellas, elegida de una tabla cerrada, y como mucho cuántas veces.
"""

import shutil
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from motor import control
from motor.actions import Actions
from motor.contracts import Problem
from motor.intents import read
from motor.projects import Projects


class KeyTests(unittest.TestCase):
    def setUp(self):
        self.pressed = []
        self.old_platform = sys.platform

    def tearDown(self):
        sys.platform = self.old_platform

    def _windows(self):
        """Hacer pasar esto por Windows, con un teclado de mentira."""
        sys.platform = "win32"

        class Fake:
            user32 = type("U", (), {
                "keybd_event": staticmethod(
                    lambda code, a, flags, b: self.pressed.append((code, flags))),
                "LockWorkStation": staticmethod(lambda: 1)})

        control.ctypes = type("C", (), {"windll": Fake})
        self.addCleanup(self._restore)

    def _restore(self):
        import ctypes
        control.ctypes = ctypes

    def test_a_key_outside_the_table_is_refused(self):
        with self.assertRaises(Problem) as caught:
            control.press("formatear_disco")
        self.assertEqual(caught.exception.code, "KEY_DENIED")

    def test_outside_windows_it_says_so_instead_of_breaking(self):
        sys.platform = "linux"
        with self.assertRaises(Problem) as caught:
            control.press("volume_up")
        self.assertEqual(caught.exception.code, "ONLY_WINDOWS")

    def test_it_presses_down_and_up(self):
        self._windows()
        control.press("volume_up", 1)
        self.assertEqual(self.pressed, [(0xAF, 0), (0xAF, control.KEYUP)])

    def test_it_cannot_be_asked_for_a_hundred_presses(self):
        # «Sube el volumen» no puede dejarlo al máximo de golpe.
        self._windows()
        control.press("volume_up", 500)
        self.assertEqual(len(self.pressed), control.MOST_PRESSES * 2)

    def test_zero_or_negative_still_presses_once(self):
        self._windows()
        control.press("play_pause", 0)
        self.assertEqual(len(self.pressed), 2)


class HeardTests(unittest.TestCase):
    """Que la frase elija la tecla, y que no se pase de lista."""

    def test_the_spoken_orders(self):
        for said, key in (("sube el volumen", "volume_up"),
                          ("baja la música", "volume_down"),
                          ("quita el sonido", "volume_mute"),
                          ("siguiente canción", "next_track"),
                          ("canción anterior", "previous_track"),
                          ("pausa", "play_pause")):
            intent = read(said)
            self.assertEqual((intent.kind, intent.text), ("pc", key), said)

    def test_airflow_is_not_the_stereo(self):
        # En climatización el volumen es caudal de aire. «Sube el volumen del
        # VEX-03» no es subir el sonido, y confundirlo sería ridículo.
        self.assertIsNone(read("sube el volumen del VEX-03"))
        self.assertIsNone(read("qué volumen mueve el conducto"))

    def test_politeness_does_not_break_the_order(self):
        self.assertEqual(read("sube el volumen por favor").text, "volume_up")
        self.assertEqual(read("baja el volumen un poco").text, "volume_down")

    def test_locking_is_its_own_kind(self):
        self.assertEqual(read("bloquea el pc").kind, "pc_big")
        # Con cola, ya no es una orden: puede ser una frase sobre otra cosa.
        self.assertIsNone(read("bloquea el pc cuando acabes"))

    def test_a_screenshot_is_understood(self):
        self.assertEqual(read("haz una captura").kind, "shot")
        self.assertEqual(read("pantallazo").kind, "shot")


class ActionTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.projects = Projects(root)
        self.root = root
        self.actions = Actions(self.projects)

    def test_volume_moves_a_step_not_a_single_notch(self):
        done = []
        import motor.actions as module
        module.press = lambda key, times=1: done.append((key, times))
        self.addCleanup(setattr, module, "press", control.press)
        out = self.actions.run(1, "sube el volumen")
        self.assertEqual(done, [("volume_up", control.STEP)])
        self.assertEqual(out["answer"], "Subo el volumen.")
        self.assertFalse(out["kept"])

    def test_a_track_change_is_one_press(self):
        done = []
        import motor.actions as module
        module.press = lambda key, times=1: done.append((key, times))
        self.addCleanup(setattr, module, "press", control.press)
        self.actions.run(1, "siguiente canción")
        self.assertEqual(done, [("next_track", 1)])

    def test_the_screenshot_goes_to_the_project_folder_when_there_is_one(self):
        asked = []
        import motor.actions as module
        module.screenshot = lambda folder: (asked.append(Path(folder)),
                                            {"shot": str(Path(folder) / "p.png")})[1]
        self.addCleanup(setattr, module, "screenshot", control.screenshot)
        obra = self.root / "obra"
        obra.mkdir()
        self.projects.set_folder(1, str(obra))
        out = self.actions.run(1, "haz una captura")
        self.assertEqual(asked[0], obra / "Capturas ALPHA")
        self.assertIn("p.png", out["answer"])

    def test_without_a_project_folder_it_still_has_somewhere_to_put_it(self):
        # Projects no tiene .root: usarlo dejaba esto roto justo en el caso
        # normal, el del proyecto sin carpeta.
        asked = []
        import motor.actions as module
        module.screenshot = lambda folder: (asked.append(Path(folder)),
                                            {"shot": str(Path(folder) / "p.png")})[1]
        self.addCleanup(setattr, module, "screenshot", control.screenshot)
        self.actions.run(1, "pantallazo")
        self.assertEqual(asked[0], self.root / "capturas")

    def test_the_answer_says_what_it_did(self):
        import motor.actions as module
        module.press = lambda key, times=1: None
        self.addCleanup(setattr, module, "press", control.press)
        self.assertEqual(self.actions.run(1, "quita el sonido")["answer"], "Silencio.")


class ShapeTests(unittest.TestCase):
    """Que todas las acciones hablen igual.

    `_open` devolvía "action" donde el resto devuelve "acted". El arnés lee
    "acted", así que abrir algo se anotaba como DONE en la bitácora y la ventana
    no sabía cómo llamarlo. Un fallo de una letra que nada detectaba.
    """

    def test_every_handler_uses_the_same_key(self):
        import inspect

        import motor.actions as module

        source = inspect.getsource(module)
        self.assertNotIn('"action":', source,
                         'una acción devuelve "action" en vez de "acted"')

    def test_the_window_has_a_name_for_every_code(self):
        import inspect
        import re
        from pathlib import Path as P

        import motor.actions as module

        codes = set(re.findall(r'"acted": "(ACT_[A-Z_]+)"', inspect.getsource(module)))
        codes |= set(re.findall(r'"(ACT_[A-Z_]+)"', inspect.getsource(module)))
        window = P("ui/alpha.js").read_text(encoding="utf-8")
        named = set(re.findall(r"(ACT_[A-Z_]+):", window))
        missing = sorted(codes - named)
        self.assertEqual(missing, [], "la ventana no sabe cómo llamar a: %s" % missing)


class SeeTests(unittest.TestCase):
    """Ver la pantalla: la captura y la mirada, encadenadas.

    Lo que se vigila: que la imagen no salga del PC, que la captura se quede
    aunque el modelo falle, y que la pregunta que llega al modelo sea limpia.
    """

    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.projects = Projects(root)
        self.root = root
        self.actions = Actions(self.projects)
        self.asked = []
        import motor.actions as module
        self.module = module
        shot = root / "pantalla.png"
        shot.write_bytes(b"\x89PNG finge que esto es una captura")
        module.screenshot = lambda folder: {"shot": str(shot)}
        self.addCleanup(setattr, module, "screenshot", control.screenshot)
        # La costura está en vision: capturar y mirar lo comparten la orden
        # hablada y el bucle, así que la regla vive en un solo sitio.
        from motor import vision
        self.vision = vision
        old_look = vision.look_at
        vision.look_at = lambda image, question: (
            self.asked.append((image, question)), ("Veo Revit abierto.", 1.2))[1]
        self.addCleanup(setattr, vision, "look_at", old_look)

    def test_it_answers_with_what_the_model_saw(self):
        out = self.actions.run(1, "qué hay en mi pantalla")
        self.assertEqual(out["answer"], "Veo Revit abierto.")
        self.assertEqual(out["acted"], "ACT_SEE")

    def test_the_image_bytes_reach_the_model(self):
        self.actions.run(1, "mira la pantalla")
        self.assertTrue(self.asked[0][0].startswith(b"\x89PNG"))

    def test_without_a_question_it_asks_for_a_description(self):
        self.actions.run(1, "qué ves")
        self.assertIn("qué se ve en esta captura", self.asked[0][1])

    def test_a_leading_and_is_dropped_from_the_question(self):
        # «Mira la pantalla Y dime qué error pone»: la «y» sobra.
        self.actions.run(1, "mira la pantalla y dime qué error pone")
        self.assertIn("dime qué error pone", self.asked[0][1])
        self.assertNotIn(": y dime", self.asked[0][1])

    def test_a_question_of_yours_still_demands_spanish(self):
        self.actions.run(1, "mira la pantalla y dime qué error pone")
        self.assertIn("en español", self.asked[0][1])
        self.assertIn("sin inventar", self.asked[0][1])

    def test_the_screenshot_stays_when_the_model_fails(self):
        self.vision.look_at = lambda image, question: (_ for _ in ()).throw(
            Problem("No está el modelo.", "EYES_MISSING", 409))
        out = self.actions.run(1, "qué hay en mi pantalla")
        self.assertIn("modelo", out["answer"])
        self.assertTrue((self.root / "pantalla.png").is_file(),
                        "la captura se perdió porque el modelo falló")

    def test_looking_is_not_the_same_as_capturing(self):
        from motor.intents import read
        self.assertEqual(read("haz una captura").kind, "shot")
        self.assertEqual(read("qué hay en mi pantalla").kind, "see")


class ShotReasonTests(unittest.TestCase):
    """«La captura no ha salido» a secas no deja nada que mirar.

    PowerShell dice en stderr por qué falló —una pantalla protegida, una
    sesión sin escritorio, un permiso— y lo estábamos tirando.
    """

    def _fails(self, stderr, code=1):
        from motor import control
        done = type("R", (), {"returncode": code, "stderr": stderr})()
        return mock.patch.object(control.subprocess, "run", lambda *a, **k: done)

    def test_it_repeats_what_powershell_said(self):
        from motor import control
        from motor.contracts import Problem
        with mock.patch.object(control.sys, "platform", "win32"):
            with self._fails(b"Access to the path is denied."):
                with self.assertRaises(Problem) as caught:
                    control.screenshot(Path(tempfile.mkdtemp()))
        self.assertIn("Access to the path is denied", str(caught.exception))

    def test_when_it_says_nothing_it_says_so(self):
        from motor import control
        from motor.contracts import Problem
        with mock.patch.object(control.sys, "platform", "win32"):
            with self._fails(b"   "):
                with self.assertRaises(Problem) as caught:
                    control.screenshot(Path(tempfile.mkdtemp()))
        self.assertIn("no ha dicho por qué", str(caught.exception))

    def test_a_very_long_complaint_is_cut(self):
        from motor import control
        from motor.contracts import Problem
        with mock.patch.object(control.sys, "platform", "win32"):
            with self._fails(b"x" * 900):
                with self.assertRaises(Problem) as caught:
                    control.screenshot(Path(tempfile.mkdtemp()))
        self.assertLess(len(str(caught.exception)), 300)


class ShotCommandTests(unittest.TestCase):
    """La captura no había funcionado nunca.

    Iba con «-Command <guion> -args <ruta>», y con -Command PowerShell lee todo
    lo que sigue como parte del guion: «-args» quedaba como una palabra suelta
    en mitad de una expresión. $args solo existe con -File o en un bloque. El
    fallo decía «Token '-args' inesperado» y nadie lo leía, porque el motivo se
    tiraba.
    """

    def _run(self):
        from motor import control
        visto = {}

        def espia(cmd, **k):
            visto["cmd"] = cmd
            visto["env"] = k.get("env") or {}
            return type("R", (), {"returncode": 1, "stderr": b"x"})()

        with mock.patch.object(control.sys, "platform", "win32"):
            with mock.patch.object(control.subprocess, "run", espia):
                try:
                    control.screenshot(Path(tempfile.mkdtemp()))
                except Exception:
                    pass
        return visto

    def test_args_is_not_passed_to_powershell(self):
        self.assertNotIn("-args", self._run()["cmd"])

    def test_the_path_travels_in_the_environment(self):
        visto = self._run()
        self.assertTrue(visto["env"].get("ALPHA_SHOT", "").endswith(".png"))

    def test_the_script_reads_it_from_there(self):
        from motor import control
        self.assertIn("$env:ALPHA_SHOT", control.SHOT)
        self.assertNotIn("$args", control.SHOT)

    def test_the_path_is_never_glued_to_the_script(self):
        # Pegarla al texto la haría ejecutable: una carpeta con comillas
        # bastaría para colar una orden.
        visto = self._run()
        guion = [part for part in visto["cmd"] if "CopyFromScreen" in part]
        self.assertTrue(guion)
        self.assertNotIn(".png", guion[0])

    def test_powershell_is_asked_for_utf8(self):
        # Sin esto sus quejas llegan en la página de códigos de la consola y
        # se leen «Car?cter».
        from motor import control
        self.assertIn("OutputEncoding", control.SHOT)


class ReasonEncodingTests(unittest.TestCase):

    def test_a_complaint_in_the_console_codepage_is_readable(self):
        from motor.control import _words
        self.assertIn("línea", _words("En línea: 1".encode("cp1252")))

    def test_utf8_still_reads(self):
        from motor.control import _words
        self.assertIn("Carácter", _words("Carácter: 350".encode("utf-8")))

    def test_nothing_said_is_not_a_crash(self):
        from motor.control import _words
        self.assertEqual(_words(None), "")
