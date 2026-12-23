"""El motor local: una vuelta del bucle de agente."""

import unittest
from unittest import mock




class RunToolsTests(unittest.TestCase):
    """La vuelta del bucle de agente: el modelo PIDE herramientas, no las ejecuta.

    Lo que se comprueba aqui es que lo pedido llega entero y que lo que viene
    mal formado se descarta en vez de convertirse en una llamada a medias.
    """

    def _answer(self, said):
        from motor import local

        def fake(route, payload, timeout=0):
            self.sent = payload
            return {"message": said, "total_duration": 1_000_000_000}

        old_ask, old_avail = local.ask_server, local.available
        local.ask_server = fake
        local.available = lambda: ("qwen3:8b",)
        try:
            return local.run_tools("qwen3:8b", [{"role": "user", "content": "hola"}],
                                   [{"type": "function", "function": {"name": "mirar"}}])
        finally:
            local.ask_server, local.available = old_ask, old_avail

    def test_passes_the_tools_along(self):
        self._answer({"content": "hecho"})
        self.assertEqual(len(self.sent["tools"]), 1)
        self.assertFalse(self.sent["think"])

    def test_reads_what_the_model_asked_for(self):
        text, asked, _ = self._answer({"content": "", "tool_calls": [
            {"function": {"name": "buscar", "arguments": {"que": "Hidrotec"}}}]})
        self.assertEqual(asked, [("buscar", {"que": "Hidrotec"})])
        self.assertEqual(text, "")

    def test_drops_a_malformed_call(self):
        # Sin nombre, o con los argumentos en texto plano, no es una llamada:
        # ejecutar media llamada es peor que no ejecutar ninguna.
        _, asked, _ = self._answer({"content": "x", "tool_calls": [
            {"function": {"arguments": {"que": "x"}}},
            {"function": {"name": "buscar", "arguments": "que=x"}},
            {},
        ]})
        self.assertEqual(asked, [])

    def test_an_answer_with_no_calls_is_fine(self):
        text, asked, _ = self._answer({"content": "Son las diez."})
        self.assertEqual((text, asked), ("Son las diez.", []))


class PullProgressTests(unittest.TestCase):
    """Bajar seis gigas sin decir nada no se distingue de un cuelgue.

    Y el motivo de Ollama se perdía detrás de «Ollama rechazó la solicitud»,
    que no dice qué pasó: ni espacio en disco, ni conexión, ni nada.
    """

    def setUp(self):
        from motor import local
        self.local = local
        local.PULL.update(model="", doing="", done=0, total=0,
                          running=False, ok=False, why="")
        self.addCleanup(local.PULL.update, dict(local.PULL))

    def _run(self, lines):
        old = self.local._pull_lines
        self.local._pull_lines = lambda model: iter(lines)
        try:
            self.local._pull_run("qwen2.5vl:7b")
        finally:
            self.local._pull_lines = old
        return self.local.pull_state()

    def test_it_counts_the_layer_it_is_on(self):
        state = self._run([{"status": "pulling manifest"},
                           {"status": "downloading", "total": 1000, "completed": 250},
                           {"status": "downloading", "total": 1000, "completed": 900},
                           {"status": "success"}])
        self.assertTrue(state["ok"])
        self.assertFalse(state["running"])
        self.assertEqual((state["done"], state["total"]), (900, 1000))
        self.assertEqual(state["why"], "")

    def test_ollamas_own_reason_reaches_the_window(self):
        state = self._run([{"status": "downloading", "total": 10, "completed": 1},
                           {"error": "no space left on device"}])
        self.assertFalse(state["ok"])
        self.assertIn("no space left", state["why"])

    def test_a_download_that_just_stops_is_not_called_done(self):
        # Sin «success» no está. Dar por buena una descarga a medias deja un
        # modelo roto que falla la primera vez que lo uses.
        state = self._run([{"status": "downloading", "total": 10, "completed": 3}])
        self.assertFalse(state["ok"])
        self.assertTrue(state["why"])

    def test_a_cut_connection_says_so(self):
        def cortada(model):
            yield {"status": "downloading", "total": 10, "completed": 1}
            raise OSError("reset")
        old = self.local._pull_lines
        self.local._pull_lines = cortada
        try:
            self.local._pull_run("qwen2.5vl:7b")
        finally:
            self.local._pull_lines = old
        self.assertIn("cortó", self.local.pull_state()["why"])

    def test_two_at_once_are_refused(self):
        from motor.contracts import Problem
        self.local.PULL["running"] = True
        with self.assertRaises(Problem) as caught:
            self.local.pull_model("qwen2.5vl:7b")
        self.assertEqual(caught.exception.code, "MODEL_BUSY")

    def test_a_model_it_does_not_know_never_starts(self):
        from motor.contracts import Problem
        with self.assertRaises(Problem):
            self.local.pull_model("algo-raro:1b")
        self.assertFalse(self.local.pull_state()["running"])


class ReleaseTests(unittest.TestCase):
    """Soltar la gráfica. Son 12 GB y la quieren tres cosas.

    El modelo que conversa ocupa 5,9 GB, el oído otro poco y la voz 3,5 GB.
    Caben, pero justo, y hasta ahora no había ninguna forma de pedir sitio: el
    modelo se quedaba media hora cargado tanto si hacía falta como si no.
    """

    def setUp(self):
        from motor import local
        self.local = local
        self.asked = []

    def _with(self, rows, fail=()):
        def fake(path, body=None, timeout=4):
            self.asked.append((path, dict(body or {})))
            if path == "ps":
                return {"models": rows}
            from motor.contracts import Problem
            if body and body.get("model") in fail:
                raise Problem("no", "MODEL_REJECTED", 502)
            return {}
        old = self.local.ask_server
        self.local.ask_server = fake
        self.addCleanup(setattr, self.local, "ask_server", old)
        return self.local.release_models()

    def test_it_asks_ollama_to_drop_each_one(self):
        out = self._with([{"name": "qwen3:8b"}, {"name": "qwen2.5vl:7b"}])
        self.assertEqual(out["freed"], ["qwen3:8b", "qwen2.5vl:7b"])
        # keep_alive 0 es como se le dice a Ollama que lo descargue ya.
        drops = [body for path, body in self.asked if path == "generate"]
        self.assertEqual([d["keep_alive"] for d in drops], [0, 0])

    def test_nothing_loaded_is_not_an_error(self):
        out = self._with([])
        self.assertEqual(out["freed"], [])
        self.assertEqual(out["why"], "")

    def test_one_that_refuses_does_not_stop_the_rest(self):
        out = self._with([{"name": "terco:1b"}, {"name": "qwen3:8b"}],
                         fail={"terco:1b"})
        self.assertEqual(out["freed"], ["qwen3:8b"])

    def test_rows_that_make_no_sense_are_skipped(self):
        out = self._with([{"name": ""}, "ruido", {"sin": "nombre"}, {"name": "qwen3:8b"}])
        self.assertEqual(out["freed"], ["qwen3:8b"])

    def test_with_ollama_shut_it_says_so_instead_of_pretending(self):
        from motor.contracts import Problem

        def caido(path, body=None, timeout=4):
            raise Problem("no", "MODEL_OFFLINE", 503)
        old = self.local.ask_server
        self.local.ask_server = caido
        self.addCleanup(setattr, self.local, "ask_server", old)
        out = self.local.release_models()
        self.assertEqual(out["freed"], [])
        self.assertTrue(out["why"])


class EyesInstalledTests(unittest.TestCase):
    """El modelo que mira la pantalla no salía nunca como instalado.

    `available()` filtra por MODELS, que son los que sirven para conversar, y
    el de vista no está ahí a propósito: no conversa. Preguntarle a esa lista
    si está el de vista daba «no» siempre, así que la descarga terminaba bien
    y la vista no funcionaba nunca. Ni una vez.
    """

    def _tags(self, *names):
        from motor import local
        return mock.patch.object(
            local, "ask_server",
            lambda ruta, *a, **k: {"models": [{"name": n} for n in names]})

    def test_the_vision_model_counts_as_installed(self):
        from motor import local
        with self._tags("qwen3:8b", local.EYES):
            self.assertTrue(local.eyes_here())

    def test_without_it_it_is_not_installed(self):
        from motor import local
        with self._tags("qwen3:8b"):
            self.assertFalse(local.eyes_here())

    def test_it_is_not_offered_as_a_model_to_talk_to(self):
        # Sale de la lista de conversar a propósito: no sirve para eso.
        from motor import local
        with self._tags("qwen3:8b", local.EYES):
            self.assertNotIn(local.EYES, local.available())

    def test_a_model_on_another_machine_does_not_count(self):
        from motor import local
        with mock.patch.object(local, "ask_server", lambda *a, **k: {
                "models": [{"name": local.EYES, "remote_host": "otro"}]}):
            self.assertFalse(local.eyes_here())

    def test_the_card_can_say_what_ollama_does_list(self):
        from motor import local
        with self._tags("llava:7b", "qwen3:8b"):
            self.assertEqual(local.unknown_models(), ["llava:7b"])

    def test_looking_at_the_screen_works_once_it_is_installed(self):
        # La prueba que faltaba: que look() deje de decir EYES_MISSING.
        from motor import local
        with self._tags("qwen3:8b", local.EYES):
            self.assertTrue(local.eyes_here(),
                            "con el modelo puesto, mirar la pantalla no puede negarse")


class HeatTests(unittest.TestCase):
    """Cuánto se suelta el modelo, según para qué es la llamada.

    El 0.18 venía de la entrega original, cuando ALPHA era un cuaderno que
    recitaba datos. Para conversar es muy bajo: a esa temperatura un asistente
    contesta siempre igual, y eso es parte de lo que hace que suene a máquina.
    Nadie lo decidió para conversar; se heredó.
    """

    def _options(self, call):
        from motor import local
        visto = {}

        def fake(route, payload, timeout=0):
            visto.update(payload)
            return {"message": {"content": "listo"}, "response": "listo",
                    "total_duration": 1_000_000_000}

        old_ask, old_avail = local.ask_server, local.available
        local.ask_server = fake
        local.available = lambda: ("qwen3:8b",)
        try:
            call()
        finally:
            local.ask_server, local.available = old_ask, old_avail
        return visto.get("options", {})

    def test_talking_is_loose_enough_to_sound_human(self):
        from motor import local
        got = self._options(lambda: local.run_model("qwen3:8b", "eres ALPHA", "hola"))
        self.assertGreaterEqual(got["temperature"], 0.5,
                                "a esta temperatura contesta siempre igual")

    def test_reading_a_screen_is_not_improvised(self):
        from motor import local
        self.assertLessEqual(local.HEAT_LOOK, 0.2,
                             "leer un diálogo de Windows no se imagina")

    def test_choosing_a_tool_stays_reliable(self):
        from motor import local
        # Una llamada mal formada se descarta entera: más imaginación aquí son
        # más pasos tirados.
        self.assertLess(local.HEAT_TOOLS, local.HEAT_TALK)
        self.assertLessEqual(local.HEAT_TOOLS, 0.5)

    def test_every_call_says_how_loose_it_is(self):
        from motor import local
        # Sin esto, una llamada nueva hereda el valor de al lado sin querer,
        # que es exactamente como el 0.18 acabó en el bucle de agente.
        from pathlib import Path
        source = Path(local.__file__).read_text(encoding="utf-8")
        self.assertNotIn('"temperature": 0', source,
                         "hay una temperatura escrita a pelo en vez de con su nombre")
