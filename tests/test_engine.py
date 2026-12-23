"""El motor local: una vuelta del bucle de agente."""

import unittest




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
