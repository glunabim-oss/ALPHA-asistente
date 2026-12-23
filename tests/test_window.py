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

        engines = Engines(None, None, None, transcribe, None)
        harness = Harness(Assistant(Projects(self.root), engines), Audit(self.root))
        job = threading.Thread(target=dictate, daemon=True)
        job.start()
        self.addCleanup(self.release.set)
        self.assertTrue(self.started.wait(3))
        return harness, job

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
