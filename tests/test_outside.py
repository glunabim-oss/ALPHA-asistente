"""Lo único de ALPHA que sale de tu PC.

Lo que se vigila, por orden de importancia:
  1. Que esté apagado de fábrica.
  2. Que apagado NO salga nada, ni se intente.
  3. Que lo que sale sea el sitio o el término, y nada tuyo.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from motor import outside
from motor.actions import Actions
from motor.contracts import Problem
from motor.intents import read
from motor.projects import Projects

SPOT = {"results": [{"name": "Valencia", "admin1": "Comunidad Valenciana",
                     "latitude": 39.47, "longitude": -0.38}]}
SKY = {"current": {"temperature_2m": 8.1, "weather_code": 0, "wind_speed_10m": 4.3},
       "daily": {"temperature_2m_max": [16.6, 17.9], "temperature_2m_min": [8.1, 9.0],
                 "precipitation_probability_max": [0, 10]}}


class SwitchTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.projects = Projects(root)
        self.actions = Actions(self.projects)
        self.went = []
        self.old_fetch = outside.fetch

        def spy(url, params):
            self.went.append((url, params))
            return SPOT if "geocoding" in url else SKY

        outside.fetch = spy
        self.addCleanup(setattr, outside, "fetch", self.old_fetch)

    def test_it_is_off_when_alpha_is_new(self):
        self.assertFalse(self.projects.outside()["allowed"])

    def test_while_off_nothing_leaves_the_pc(self):
        out = self.actions.run(1, "qué tiempo hace en Valencia")
        self.assertIn("apagado", out["answer"])
        self.assertEqual(self.went, [], "salió a internet estando apagado")

    def test_once_on_it_answers(self):
        self.projects.save_outside(True, "Valencia")
        out = self.actions.run(1, "qué tiempo hace")
        self.assertIn("8 grados", out["answer"])
        self.assertIn("despejado", out["answer"])

    def test_only_the_place_leaves(self):
        # Que no se cuele nada tuyo en la petición.
        self.projects.save_owner("Gabriel", "ingeniero en GELA")
        self.projects.add_note(1, "El VEX-03 lleva filtros F7")
        self.projects.save_outside(True, "Valencia")
        self.actions.run(1, "qué tiempo hace")
        sent = str(self.went)
        for secret in ("Gabriel", "GELA", "VEX", "F7", "Personal", "ingeniero"):
            self.assertNotIn(secret, sent, secret + " salió del PC")

    def test_turning_it_off_keeps_the_city(self):
        self.projects.save_outside(True, "Valencia")
        self.assertEqual(self.projects.save_outside(False)["place"], "Valencia")

    def test_without_a_city_it_asks_instead_of_guessing(self):
        self.projects.save_outside(True, "")
        out = self.actions.run(1, "qué tiempo hace")
        self.assertIn("Dime de qué sitio", out["answer"])
        self.assertEqual(self.went, [])


class HeardTests(unittest.TestCase):
    def test_asking_for_the_weather(self):
        self.assertEqual(read("qué tiempo hace en Valencia").text, "Valencia")
        self.assertEqual(read("el tiempo en Madrid").text, "Madrid")
        self.assertEqual(read("qué tiempo hace").text, "")

    def test_a_day_is_not_a_city(self):
        # «Va a llover mañana» tomaba «mañana» por una ciudad y la buscaba.
        for said in ("va a llover mañana", "va a llover el viernes",
                     "qué tiempo hace esta tarde"):
            intent = read(said)
            self.assertEqual((intent.kind, intent.text), ("weather", ""), said)

    def test_naming_wikipedia_beats_the_local_search(self):
        # Empieza por «busca», pero no es buscar en lo tuyo.
        self.assertEqual(read("busca en wikipedia ventilación").kind, "wiki")
        self.assertEqual(read("búscalo en internet recuperadores").kind, "wiki")
        self.assertEqual(read("busca VEX-03").kind, "search")

    def test_what_is_goes_outside(self):
        self.assertEqual(read("qué es un recuperador de calor").text,
                         "recuperador de calor")


class NetworkTests(unittest.TestCase):
    """Que un servicio caído o lento no rompa ALPHA, solo lo diga."""

    def _raising(self, error):
        import urllib.request

        def boom(*args, **kw):
            raise error

        old = urllib.request.urlopen
        urllib.request.urlopen = boom
        self.addCleanup(setattr, urllib.request, "urlopen", old)

    def test_no_connection_is_said_not_crashed(self):
        import urllib.error
        self._raising(urllib.error.URLError("sin red"))
        with self.assertRaises(Problem) as caught:
            outside.fetch("https://example.invalid", {})
        self.assertEqual(caught.exception.code, "OUTSIDE_DOWN")

    def test_too_many_requests_says_to_wait(self):
        import urllib.error
        self._raising(urllib.error.HTTPError("u", 429, "slow down", {}, None))
        with self.assertRaises(Problem) as caught:
            outside.fetch("https://example.invalid", {})
        self.assertEqual(caught.exception.code, "OUTSIDE_BUSY")

    def test_an_empty_place_is_refused_before_leaving(self):
        with self.assertRaises(Problem) as caught:
            outside.weather(" ")
        self.assertEqual(caught.exception.code, "OUTSIDE_ARGS")

    def test_the_header_carries_nothing_personal(self):
        self.assertEqual(outside.CLIENT, "ALPHA/0.1 (asistente local)")
        for secret in ("@", "gmail", "Gabriel", "GELA"):
            self.assertNotIn(secret, outside.CLIENT)


class LoopTests(unittest.TestCase):
    """Que el modelo no pueda ni pedir lo que está apagado.

    No basta con que la herramienta se niegue: con el interruptor apagado no
    debe aparecer en el catálogo que se le manda. No se puede pedir lo que no
    existe.
    """

    def setUp(self):
        from motor.services import Assistant, Engines
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.projects = Projects(root)
        self.offered = []

        def tools(model, messages, tools, tokens=700):
            self.offered.append([t["function"]["name"] for t in tools])
            return "Listo.", [], 0.1

        self.app = Assistant(self.projects,
                             Engines(*([lambda *a, **k: {}] * 9), tools))

    def _ask(self):
        self.app.chat({"id": 1, "question": "qué tiempo hace en Valencia",
                       "model": "qwen3:8b", "talk": False})

    def test_while_off_the_model_is_not_even_offered_them(self):
        self._ask()
        for name in ("tiempo", "wikipedia"):
            self.assertNotIn(name, self.offered[0],
                             name + " se le ofreció estando apagado")

    def test_once_on_they_are_there(self):
        self.projects.save_outside(True, "Valencia")
        self._ask()
        for name in ("tiempo", "wikipedia"):
            self.assertIn(name, self.offered[0])

    def test_the_rest_of_the_catalogue_is_untouched(self):
        self._ask()
        for name in ("buscar", "agenda", "apuntar", "abrir"):
            self.assertIn(name, self.offered[0])
