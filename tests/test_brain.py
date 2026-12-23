"""Quien piensa, y que pasa cuando la nube no contesta.

El respaldo es lo que hace que el cerebro en la nube se pueda usar a diario:
sin el, un corte de internet deja a ALPHA muda. Y el limite del respaldo
importa igual: un fallo MIO no se tapa con el modelo local, porque entonces
nadie se entera hasta que mira la factura.
"""
import unittest
from unittest import mock

from motor import brain
from motor.contracts import Problem


class WhoThinksTests(unittest.TestCase):
    def test_a_cloud_name_is_recognised(self):
        self.assertTrue(brain.is_cloud("claude-sonnet-5-6"))
        self.assertTrue(brain.is_cloud("claude-haiku-5-5"))

    def test_a_local_name_is_not(self):
        self.assertFalse(brain.is_cloud("qwen3:8b"))
        self.assertFalse(brain.is_cloud(""))

    def test_a_local_model_never_touches_the_cloud(self):
        with mock.patch.object(brain.local, "run_model",
                               return_value=("hola", 0.2)) as pc, \
             mock.patch.object(brain.cloud, "run_model") as nube:
            got = brain.run_model("qwen3:8b", "s", "p")
        self.assertEqual(got, ("hola", 0.2))
        pc.assert_called_once()
        nube.assert_not_called()
        self.assertEqual(brain.LAST["where"], "pc")


class FallbackTests(unittest.TestCase):
    """Sin internet, ALPHA sigue hablando. Con un fallo mio, se nota."""

    def setUp(self):
        self.here = mock.patch.object(brain, "here", return_value=["qwen3:8b"])
        self.here.start()
        self.addCleanup(self.here.stop)

    def _cloud_fails(self, code):
        return mock.patch.object(
            brain.cloud, "run_model",
            side_effect=Problem("la nube no va", code, 503))

    def test_with_no_internet_it_answers_from_the_pc(self):
        with self._cloud_fails("NO_NET"), \
             mock.patch.object(brain.local, "run_model",
                               return_value=("desde el pc", 1.1)) as pc:
            got = brain.run_model("claude-sonnet-5-6", "s", "p")
        self.assertEqual(got, ("desde el pc", 1.1))
        self.assertEqual(pc.call_args[0][0], "qwen3:8b", "cae a un modelo que ESTA")
        self.assertEqual(brain.LAST["where"], "pc")

    def test_falling_back_is_never_silent(self):
        """Si no se dice, parece que la nube va y en realidad no se usa."""
        with self._cloud_fails("NO_NET"), \
             mock.patch.object(brain.local, "run_model", return_value=("x", 1.0)):
            brain.run_model("claude-sonnet-5-6", "s", "p")
        self.assertTrue(brain.why_it_fell(), "tiene que quedar dicho por que cayo")

    def test_no_key_falls_back_too(self):
        with self._cloud_fails("NO_KEY"), \
             mock.patch.object(brain.local, "run_model", return_value=("x", 1.0)) as pc:
            brain.run_model("claude-sonnet-5-6", "s", "p")
        pc.assert_called_once()

    def test_a_missing_package_falls_back_too(self):
        with self._cloud_fails("NO_SDK"), \
             mock.patch.object(brain.local, "run_model", return_value=("x", 1.0)) as pc:
            brain.run_model("claude-sonnet-5-6", "s", "p")
        pc.assert_called_once()

    def test_a_bad_request_does_NOT_fall_back(self):
        """Un 400 es culpa mia. Taparlo con el modelo local lo esconde."""
        with self._cloud_fails("CLOUD_REFUSED"), \
             mock.patch.object(brain.local, "run_model") as pc:
            with self.assertRaises(Problem) as caught:
                brain.run_model("claude-sonnet-5-6", "s", "p")
        self.assertEqual(caught.exception.code, "CLOUD_REFUSED")
        pc.assert_not_called()

    def test_a_refusal_does_NOT_fall_back(self):
        with self._cloud_fails("REFUSED"), \
             mock.patch.object(brain.local, "run_model") as pc:
            with self.assertRaises(Problem):
                brain.run_model("claude-sonnet-5-6", "s", "p")
        pc.assert_not_called()

    def test_with_nothing_downloaded_it_says_the_real_reason(self):
        """Sin respaldo, el usuario tiene que leer el fallo de la nube, no otro."""
        with mock.patch.object(brain, "here", return_value=[]), \
             self._cloud_fails("NO_NET"):
            with self.assertRaises(Problem) as caught:
                brain.run_model("claude-sonnet-5-6", "s", "p")
        self.assertEqual(caught.exception.code, "NO_NET")

    def test_the_tool_loop_falls_back_the_same_way(self):
        """Lo que vale para hablar vale para actuar: es el mismo bucle."""
        with mock.patch.object(brain.cloud, "run_tools",
                               side_effect=Problem("sin red", "NO_NET", 503)), \
             mock.patch.object(brain.local, "run_tools",
                               return_value=("x", [], 1.0)) as pc:
            got = brain.run_tools("claude-sonnet-5-6", [], [])
        self.assertEqual(got, ("x", [], 1.0))
        pc.assert_called_once()

    def test_every_outside_code_has_a_fallback(self):
        """La lista entera, no una muestra."""
        for code in brain.OUTSIDE:
            with self.subTest(code=code):
                with self._cloud_fails(code), \
                     mock.patch.object(brain.local, "run_model",
                                       return_value=("x", 1.0)) as pc:
                    brain.run_model("claude-sonnet-5-6", "s", "p")
                pc.assert_called_once()


class WithoutOllamaTests(unittest.TestCase):
    """Con el cerebro en la nube, no tener Ollama pasa a ser lo normal."""

    def test_the_card_survives_ollama_being_closed(self):
        with mock.patch.object(brain.local, "available",
                               side_effect=Problem("cerrado", "MODEL_OFFLINE", 503)):
            got = brain.models()
        self.assertEqual(got["local_here"], [])
        self.assertEqual(got["cloud_default"], brain.cloud.DEFAULT)

    def test_the_state_survives_it_too(self):
        with mock.patch.object(brain.local, "available",
                               side_effect=Problem("cerrado", "MODEL_OFFLINE", 503)):
            got = brain.brain_state()
        self.assertIn("cloud", got)


class PrivacyTests(unittest.TestCase):
    def test_the_state_never_carries_the_key(self):
        got = brain.brain_state()
        self.assertNotIn("sk-ant", repr(got))
        self.assertIsInstance(got["cloud_ready"], bool,
                              "si hay clave es un si o un no, no la clave")


if __name__ == "__main__":
    unittest.main()
