"""Ventana de Windows con navegadores y procesos simulados. No se abre nada real."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

from motor import window
from motor.audit import Audit
from motor.contracts import Problem
from motor.harness import Harness
from motor.projects import Projects
from motor.services import Assistant, Engines


class WindowTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.edge = self.root / "ProgramFiles(x86)" / "Microsoft/Edge/Application/msedge.exe"
        self.chrome = self.root / "ProgramFiles" / "Google/Chrome/Application/chrome.exe"
        for program in (self.edge, self.chrome):
            program.parent.mkdir(parents=True)
            program.touch()
        self.environment = {key: str(self.root / key)
                            for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")}
        stack.enter_context(patch.object(window, "os", SimpleNamespace(environ=self.environment)))
        self.launch = stack.enter_context(patch.object(window.subprocess, "Popen"))

    def test_edge_comes_first_and_chrome_is_the_substitute(self):
        self.assertEqual(window.find_browser(), self.edge)
        self.edge.unlink()
        self.assertEqual(window.find_browser(), self.chrome)
        self.chrome.unlink()
        self.assertIsNone(window.find_browser())

    def test_window_hides_the_address_bar_and_uses_its_own_profile(self):
        profile = self.root / "ventana"
        self.assertIsNotNone(window.open_window("http://127.0.0.1:9/#clave", profile))
        command = self.launch.call_args.args[0]
        self.assertEqual(command[0], str(self.edge))
        self.assertIn("--app=http://127.0.0.1:9/#clave", command)
        self.assertIn("--user-data-dir=" + str(profile), command)
        self.assertTrue(profile.is_dir())
        self.assertNotIn("--headless", command)

    def test_without_a_browser_alpha_still_starts(self):
        self.edge.unlink()
        self.chrome.unlink()
        self.assertIsNone(window.open_window("http://127.0.0.1:9/", self.root / "ventana"))
        self.launch.assert_not_called()

    def test_a_browser_that_refuses_to_start_is_not_fatal(self):
        self.launch.side_effect = OSError()
        self.assertIsNone(window.open_window("http://127.0.0.1:9/", self.root / "ventana"))

    def working_harness(self):
        """Arnés con un dictado que se queda esperando una señal de la prueba."""
        self.started, self.release = threading.Event(), threading.Event()

        def transcribe(data, *, dictate):
            self.started.set()
            self.release.wait(5)
            return "texto"

        def dictate():
            # La prueba puede terminar antes que el trabajo; el fallo no es del producto.
            try:
                harness.run(uuid.uuid4().hex, "dictate", 5, lambda n: b"AUDIO")
            except Problem:
                pass

        engines = Engines(None, None, None, transcribe, None, None, None, None, None)
        harness = Harness(Assistant(Projects(self.root), engines), Audit(self.root))
        job = threading.Thread(target=dictate, daemon=True)
        job.start()
        # El orden importa, y addCleanup es al reves: lo ultimo apuntado corre
        # primero. Asi que primero se suelta el hilo y DESPUES se le espera.
        #
        # Sin el join, el hilo seguia escribiendo en la carpeta temporal
        # mientras esta se borraba: «OSError: Directory not empty». Aqui no
        # pasaba nunca por azar de tiempos, y en el CI fallo a la primera. Lo
        # registra `working_harness` y no cada prueba, para que ninguna que la
        # use pueda olvidarselo.
        self.addCleanup(job.join, 3)
        self.addCleanup(self.release.set)
        self.assertTrue(self.started.wait(3))
        return harness, job

    def test_only_one_alpha_at_a_time_in_the_same_profile(self):
        """El segundo iniciador no debe levantar otro servicio sobre los mismos datos."""
        first = window.claim_single_instance(self.root)
        self.assertIsNotNone(first)
        self.addCleanup(first.close)
        self.assertIsNone(window.claim_single_instance(self.root))
        first.close()
        second = window.claim_single_instance(self.root)
        self.assertIsNotNone(second, "cerrar ALPHA debe liberar el turno")
        second.close()

    def test_another_profile_is_independent(self):
        """Dos perfiles de Windows distintos pueden usar ALPHA a la vez."""
        mine = window.claim_single_instance(self.root)
        self.addCleanup(mine.close)
        other = window.claim_single_instance(self.root / "otro")
        self.assertIsNotNone(other)
        other.close()

    def test_with_no_window_of_its_own_there_is_nothing_to_focus(self):
        # EnumWindows recorre el escritorio de verdad. Aquí no se le deja: la
        # regla es que si no encuentra la ventana de ALPHA, lo diga, y eso se
        # comprueba igual sin tocar el escritorio de quien corre las pruebas.
        with patch.object(window, "ctypes", SimpleNamespace()):
            self.assertFalse(window.focus_existing_window())

    def test_the_startup_log_records_without_growing_without_limit(self):
        """Sin consola, inicio.log es lo unico que queda de un arranque."""
        window.record(self.root, "primera linea")
        window.record(self.root, "segunda linea")
        log = self.root / window.LOG
        self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 2)
        self.assertIn("segunda linea", log.read_text(encoding="utf-8"))
        log.write_text("x" * (window.LOG_LIMIT + 1), encoding="utf-8")
        window.record(self.root, "despues de la poda")
        self.assertEqual(log.read_text(encoding="utf-8").count("x"), 0)
        self.assertIn("despues de la poda", log.read_text(encoding="utf-8"))

    def test_a_folder_that_cannot_be_written_does_not_stop_alpha(self):
        obstacle = self.root / "obstaculo"
        obstacle.write_text("no soy una carpeta", encoding="utf-8")
        window.record(obstacle / "datos", "se pierde en silencio")
        self.assertTrue(obstacle.is_file())

    def test_without_windows_there_is_no_console_nor_message_box(self):
        # NUNCA llamar a show_message de verdad: MessageBoxW es modal y espera a
        # que alguien pulse Aceptar. Esta prueba colgó la primera pasada del CI
        # en Windows durante media hora, y en MOONBIM habría abierto un cuadro
        # de diálogo en mitad de las pruebas. Solo pasaba por correr en Linux,
        # donde ctypes.windll no existe y la llamada se cae sola.
        #
        # Lo que de verdad se comprueba es la regla: que un aviso imposible se
        # cuente como «no se pudo», no como un fallo de ALPHA.
        with patch.object(window, "ctypes", SimpleNamespace()):
            self.assertFalse(window.has_console())
            self.assertFalse(window.show_message("aviso de prueba"))

    def test_a_message_that_cannot_be_shown_is_not_a_crash(self):
        class Rota:
            class windll:
                class user32:
                    @staticmethod
                    def MessageBoxW(*a):
                        raise OSError("sin escritorio")

        with patch.object(window, "ctypes", Rota):
            self.assertFalse(window.show_message("aviso"))

    def test_a_message_that_can_be_shown_says_so(self):
        dicho = []

        class Va:
            class windll:
                class user32:
                    @staticmethod
                    def MessageBoxW(parent, text, title, flags):
                        dicho.append((text, title))
                        return 1

        with patch.object(window, "ctypes", Va):
            self.assertTrue(window.show_message("se rompio algo"))
        self.assertEqual(dicho, [("se rompio algo", "ALPHA")])

    def test_closing_the_window_respects_the_work_in_progress(self):
        harness, job = self.working_harness()
        server = SimpleNamespace(closed=False)
        server.shutdown = lambda: setattr(server, "closed", True)
        closing = threading.Thread(target=window.close_with_window,
                                   args=(SimpleNamespace(wait=lambda: None), server, harness, 5),
                                   daemon=True)
        closing.start()
        time.sleep(0.4)
        self.assertFalse(server.closed, "ALPHA se cerró durante una transcripción")
        self.release.set()
        job.join(3)
        closing.join(3)
        self.assertTrue(server.closed)

    def test_an_operation_that_never_ends_does_not_keep_alpha_open(self):
        harness, _ = self.working_harness()
        server = SimpleNamespace(closed=False)
        server.shutdown = lambda: setattr(server, "closed", True)
        window.close_with_window(SimpleNamespace(wait=lambda: None), server, harness, 0.2)
        self.assertTrue(server.closed)
