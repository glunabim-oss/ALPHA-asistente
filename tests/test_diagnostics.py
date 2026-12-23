"""Recorrido del diagnóstico de Windows con dispositivos y motores simulados."""
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
from unittest.mock import MagicMock, patch

from motor import hardware, local
from motor.contracts import Problem
from motor.audit import Audit
from motor.harness import Harness
from motor.projects import Projects
from motor.services import Assistant, Engines


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.smi = self.root / "System32" / "nvidia-smi.exe"
        self.smi.parent.mkdir()
        self.smi.touch()
        winreg = MagicMock()
        winreg.QueryValueEx.return_value = ("CPU simulada", 1)
        stack.enter_context(patch.dict(sys.modules, winreg=winreg))
        stack.enter_context(patch.object(hardware, "WINDOWS", True))
        env = SimpleNamespace(environ={"SystemRoot": str(self.root)}, path=SimpleNamespace(isdir=lambda d: True))
        stack.enter_context(patch.object(hardware, "os", env))

        def fill(ptr):
            ptr._obj.total = 24 * 2**30
            ptr._obj.free = 7 * 2**30
            return 1

        self.kernel = SimpleNamespace(GlobalMemoryStatusEx=fill)
        stack.enter_context(patch.object(hardware.ctypes, "windll",
                                         SimpleNamespace(kernel32=self.kernel), create=True))
        self.run = stack.enter_context(patch.object(hardware.subprocess, "run"))
        self.run.return_value.stdout = "NVIDIA GeForce RTX 3060, 12288, 8192\r\n"
        self.space = stack.enter_context(patch.object(hardware.shutil, "disk_usage"))
        self.space.return_value = SimpleNamespace(free=40 * 2**30)
        self.ollama = stack.enter_context(patch.object(local, "ask_server"))
        self.ollama.return_value = {"models": [{"name": "qwen3:8b"}]}
        stack.enter_context(patch.object(local, "audio_ready", return_value=True))
        stack.enter_context(patch.object(local, "ROOT", self.root))

    def test_windows_gpu_path_through_harness(self):
        engines = Engines(local.diagnostics, None, None, None, None, local.engine_state, None, None, None)
        audit = Audit(self.root)
        app = Harness(Assistant(Projects(self.root), engines), audit)
        state = app.run("a"*32, "diagnostic", 2, lambda size: b"{}")
        self.assertEqual(audit.report()["events"][-1]["phase"], "OK")
        self.assertEqual(self.run.call_args.args[0][0], str(self.smi))
        self.assertEqual(state["warnings"], [])
        self.assertIn("RTX 3060", state["gpu"])
        self.assertIn("12.0 GB", state["gpu"])
        self.assertIn("24.0 GB", state["ram"])
        self.assertEqual(state["cpu"], "CPU simulada")
        self.assertEqual(state["models"], ["qwen3:8b"])
        self.assertTrue(state["audio"])

    def test_missing_nvidia_utility_preserves_voice_and_ollama(self):
        self.smi.unlink()
        data = local.diagnostics()
        self.run.assert_not_called()
        self.assertEqual(data["warnings"], ["DIAG_GPU"])
        self.assertEqual(data["gpu"], "Sin lectura")
        self.assertTrue(data["audio"] and data["online"])
        self.assertEqual(data["models"], ["qwen3:8b"])

    def test_slow_or_incompatible_nvidia_utility(self):
        for failure in (subprocess.TimeoutExpired("nvidia-smi", 6), PermissionError(), None):
            with self.subTest(failure=failure):
                self.run.side_effect = failure
                self.run.return_value.stdout = "GPU, N/A, N/A"
                state = local.diagnostics()
                self.assertIn("DIAG_GPU", state["warnings"])
                self.assertTrue(state["audio"] and state["online"])

    def test_unreadable_disk_and_memory_do_not_block_other_sensors(self):
        self.space.side_effect = [PermissionError(), SimpleNamespace(free=18 * 2**30)]
        self.kernel.GlobalMemoryStatusEx = lambda ptr: 0
        data = local.diagnostics()
        self.assertEqual(data["disk"], {"D:/": 18.0})
        self.assertEqual(data["warnings"], ["DIAG_RAM", "DIAG_DISK_C"])
        self.assertIn("RTX 3060", data["gpu"])
        self.assertEqual(data["models"], ["qwen3:8b"])

    def test_partial_ollama_response_does_not_advertise_download(self):
        for tags in ({}, {"models": None}, {"models": [None]}):
            self.ollama.return_value = tags
            data = local.diagnostics()
            self.assertFalse(data["online"])
            self.assertEqual(data["model_error"], "MODEL_LIST")
            self.assertTrue(data["audio"])

    def test_offline_model_does_not_block_whisper(self):
        self.ollama.side_effect = local.Problem("Fallo simulado", "MODEL_OFFLINE", 503)
        data = local.diagnostics()
        self.assertEqual(data["model_error"], "MODEL_OFFLINE")
        self.assertTrue(data["audio"])
        self.assertEqual(data["warnings"], [])


class EngineStateTests(unittest.TestCase):
    """Donde corre el modelo y en qué se fue el tiempo. Es lo que distingue
    «tardó porque se estaba cargando» de «tarda siempre»."""

    def test_the_breakdown_separates_loading_from_writing(self):
        out = local._breakdown({"total_duration": 97_000_000_000,
                                "load_duration": 61_000_000_000,
                                "prompt_eval_duration": 900_000_000,
                                "eval_duration": 35_100_000_000, "eval_count": 142})
        self.assertEqual((out["total_s"], out["load_s"], out["answer_s"]), (97.0, 61.0, 35.1))
        self.assertEqual(out["rate"], 4.0)

    def test_a_model_already_loaded_reports_no_loading_time(self):
        out = local._breakdown({"total_duration": 3_000_000_000, "load_duration": 0,
                                "eval_duration": 2_800_000_000, "eval_count": 140})
        self.assertIsNone(out["load_s"])
        self.assertEqual(out["rate"], 50.0)

    def test_nonsense_from_ollama_does_not_become_a_number(self):
        out = local._breakdown({"total_duration": "pronto", "eval_count": -3})
        self.assertEqual((out["total_s"], out["words"]), (None, None))
        self.assertNotIn("rate", out)

    def test_it_says_whether_the_model_sits_in_the_graphics_card(self):
        for size, vram, where in ((8_000_000_000, 8_000_000_000, "gpu"),
                                  (8_000_000_000, 0, "cpu"),
                                  (8_000_000_000, 4_000_000_000, "mixed")):
            with mock.patch.object(local, "ask_server",
                                   return_value={"models": [{"name": "qwen3:8b",
                                                             "size": size, "size_vram": vram}]}):
                self.assertEqual(local.engine_state()["loaded"][0]["where"], where)

    def test_with_ollama_closed_it_says_so_instead_of_failing(self):
        with mock.patch.object(local, "ask_server",
                               side_effect=Problem("cerrado", "MODEL_OFFLINE", 503)):
            self.assertEqual(local.engine_state()["error"], "MODEL_OFFLINE")

    def test_a_row_without_sizes_is_ignored_rather_than_guessed(self):
        with mock.patch.object(local, "ask_server",
                               return_value={"models": [{"name": "x"}, "basura"]}):
            self.assertEqual(local.engine_state()["loaded"], [])
