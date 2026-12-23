"""Comprobaciones de la frontera del proceso de voz, sin instalar los modelos."""
import io
import math
import struct
import subprocess
from types import SimpleNamespace
import tempfile
from pathlib import Path
import unittest
from unittest import mock
from unittest.mock import patch
import wave

from motor import audio, voice
from motor.contracts import Problem


class VoiceTests(unittest.TestCase):
    @patch("motor.voice.audio_ready", return_value=True)
    @patch("motor.voice.subprocess.run")
    def test_probe_requires_exact_acknowledgement(self, run, ready):
        run.return_value = subprocess.CompletedProcess([], 0, b"other", b"")
        with self.assertRaises(Problem):
            voice.probe_voice()
        run.return_value = subprocess.CompletedProcess([], 0, b"ALPHA_PROBE_OK\r\n", b"")
        self.assertTrue(voice.probe_voice()["ready"])
        self.assertIn("--probar", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["input"], b"")

    def test_error_marker_is_sanitized(self):
        result = subprocess.CompletedProcess([], 1, b"", b"path SECRET\nALPHA_STEP MODEL RuntimeError\r\n")
        error = voice.worker_failure(result)
        self.assertEqual(error.code, "VOICE_MODEL")
        self.assertIn("RuntimeError", str(error))
        self.assertNotIn("SECRET", str(error))

    def test_unexpected_worker_exit(self):
        result = subprocess.CompletedProcess([], -1, b"", b"ALPHA_STEP IMPORT\nALPHA_STEP INFER\n")
        self.assertEqual(voice.worker_failure(result).code, "VOICE_INFER")

    @patch("motor.voice.audio_ready", return_value=True)
    @patch("motor.voice.subprocess.run")
    def test_timeout_and_dictation_arguments(self, run, ready):
        run.side_effect = subprocess.TimeoutExpired([], 180)
        with self.assertRaises(Problem) as exc:
            voice.transcribe(b"audio", dictate=True)
        self.assertEqual(exc.exception.code, "VOICE_TIMEOUT")
        self.assertIn("--dictar", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["timeout"], 180)

    def test_pcm_is_decoded_without_pyav(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("NumPy solo es necesario en el entorno de voz")
        stream = io.BytesIO()
        with wave.open(stream, "wb") as out:
            out.setparams((1, 2, 16000, 0, "NONE", ""))
            out.writeframes(b"".join(struct.pack("<h", int(16000 * math.sin(n / 8))) for n in range(8000)))
        values = audio.samples(stream.getvalue(), np)
        self.assertEqual(len(values), 8000)
        self.assertEqual(values.dtype, np.float32)
        self.assertTrue(0.40 < np.max(values) < 0.50)


class MarkTests(unittest.TestCase):
    """Las marcas [hh:mm:ss] son de las actas. En lo dictado estorban: llegaban
    a la pantalla, a la base de proyectos y a lo que lee el modelo."""

    def test_dictation_comes_without_the_meeting_marks(self):
        with mock.patch.object(voice, "_run", return_value="[00:00:00] hola hola"):
            self.assertEqual(voice.transcribe(b"x", dictate=True), "hola hola")

    def test_several_marked_lines_become_one_sentence(self):
        said = "[00:00:00] Buenos días.\n[00:00:04] Empezamos por los filtros."
        with mock.patch.object(voice, "_run", return_value=said):
            self.assertEqual(voice.transcribe(b"x", dictate=True),
                             "Buenos días. Empezamos por los filtros.")

    def test_a_meeting_keeps_its_marks(self):
        said = "[00:00:00] Buenos días.\n[00:00:04] Empezamos."
        with mock.patch.object(voice, "_run", return_value=said):
            self.assertEqual(voice.transcribe(b"x", dictate=False), said)

    def test_something_that_looks_like_a_mark_inside_the_sentence_stays(self):
        with mock.patch.object(voice, "_run", return_value="[00:00:00] son las [12:30:00] en punto"):
            self.assertEqual(voice.transcribe(b"x", dictate=True), "son las [12:30:00] en punto")


class DeviceTests(unittest.TestCase):
    """Whisper intenta la gráfica una vez y recuerda el resultado. Un CUDA a
    medias puede tumbar el proceso en cada frase, así que lo decide quien ve
    el código de salida, no el propio proceso."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        home = Path(self.folder.name) / "whisper-small"
        home.mkdir(parents=True)
        self.addCleanup(mock.patch.object(voice, "DEVICE", home / "motor").stop)
        mock.patch.object(voice, "DEVICE", home / "motor").start()
        self.addCleanup(mock.patch.object(voice, "audio_ready", return_value=True).stop)
        mock.patch.object(voice, "audio_ready", return_value=True).start()

    def ran_on(self, calls):
        return [c.args[2] for c in calls]

    def test_it_tries_the_graphics_card_first_and_remembers_it_worked(self):
        ok = SimpleNamespace(returncode=0, stdout=b"hola", stderr=b"")
        with mock.patch.object(voice, "_attempt", return_value=ok) as run:
            self.assertEqual(voice._run(b"x", "--dictar"), "hola")
        self.assertEqual(self.ran_on(run.call_args_list), ["cuda"])
        self.assertEqual(voice.chosen_device(), "cuda")

    def test_if_the_graphics_card_fails_it_falls_back_and_does_not_retry_it(self):
        bad = SimpleNamespace(returncode=1, stdout=b"", stderr=b"ALPHA_STEP MODEL RuntimeError")
        ok = SimpleNamespace(returncode=0, stdout=b"hola", stderr=b"")
        with mock.patch.object(voice, "_attempt", side_effect=[bad, ok]) as run:
            self.assertEqual(voice._run(b"x", "--dictar"), "hola")
        self.assertEqual(self.ran_on(run.call_args_list), ["cuda", "cpu"])
        self.assertEqual(voice.chosen_device(), "cpu")
        with mock.patch.object(voice, "_attempt", return_value=ok) as again:
            voice._run(b"x", "--dictar")
        self.assertEqual(self.ran_on(again.call_args_list), ["cpu"])

    def test_a_short_recording_is_not_blamed_on_the_engine(self):
        """Devolver 2 es «hablaste poco», no «la gráfica no sirve»."""
        short = SimpleNamespace(returncode=2, stdout=b"", stderr=b"ALPHA_STEP SHORT")
        with mock.patch.object(voice, "_attempt", return_value=short) as run:
            with self.assertRaises(Problem):
                voice._run(b"x", "--dictar")
        self.assertEqual(self.ran_on(run.call_args_list), ["cuda"])
        self.assertIsNone(voice.chosen_device())

    def test_a_failure_on_the_remembered_engine_is_not_retried_elsewhere(self):
        voice.remember_device("cpu")
        bad = SimpleNamespace(returncode=1, stdout=b"", stderr=b"ALPHA_STEP INFER RuntimeError")
        with mock.patch.object(voice, "_attempt", return_value=bad) as run:
            with self.assertRaises(Problem):
                voice._run(b"x", "--dictar")
        self.assertEqual(self.ran_on(run.call_args_list), ["cpu"])

    def test_nonsense_in_the_marker_is_ignored(self):
        voice.DEVICE.write_text("la grafica", encoding="utf-8")
        self.assertIsNone(voice.chosen_device())

    def test_the_probe_says_which_engine_it_used(self):
        for said, where in ((b"ALPHA_PROBE_OK cuda", "cuda"), (b"ALPHA_PROBE_OK cpu", "cpu")):
            with mock.patch.object(voice, "_attempt",
                                   return_value=SimpleNamespace(returncode=0, stdout=said, stderr=b"")):
                self.assertEqual(voice.probe_voice()["device"], where)
