"""Comprobaciones de la frontera del proceso de voz, sin instalar los modelos."""
import io
import math
import struct
import subprocess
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
