"""La traduccion entre el formato de ALPHA y el de Claude.

Es la pieza que puede romperse en silencio: si empareja mal una llamada con su
resultado, la API contesta 400 y el fallo aparece lejos de la causa. Por eso
estas pruebas no llaman a nada: comparan diccionarios.
"""
import unittest

from motor import cloud


class ToolsTests(unittest.TestCase):
    def test_a_tool_keeps_its_name_schema_and_order(self):
        traidas = cloud.tools_for_claude([
            {"type": "function", "function": {
                "name": "abrir", "description": "Abre un programa",
                "parameters": {"type": "object", "properties": {"que": {"type": "string"}}}}},
            {"type": "function", "function": {"name": "mirar", "description": "Mira la pantalla",
                                              "parameters": {"type": "object", "properties": {}}}},
        ])
        self.assertEqual([t["name"] for t in traidas], ["abrir", "mirar"])
        self.assertEqual(traidas[0]["description"], "Abre un programa")
        self.assertEqual(traidas[0]["input_schema"]["properties"], {"que": {"type": "string"}})
        self.assertNotIn("parameters", traidas[0])

    def test_a_tool_with_no_name_is_dropped_not_sent_broken(self):
        self.assertEqual(cloud.tools_for_claude([{"function": {}}, None]), [])

    def test_a_tool_with_no_schema_still_gets_one(self):
        """Claude exige input_schema. Sin el, 400."""
        got = cloud.tools_for_claude([{"function": {"name": "hora"}}])
        self.assertEqual(got[0]["input_schema"], {"type": "object", "properties": {}})


class TalkTests(unittest.TestCase):
    def test_the_system_turn_becomes_the_system_field(self):
        system, talk = cloud.talk_for_claude([
            {"role": "system", "content": "Eres ALPHA."},
            {"role": "user", "content": "hola"},
        ])
        self.assertEqual(system, "Eres ALPHA.")
        self.assertEqual(talk, [{"role": "user", "content": "hola"}])

    def test_plain_turns_pass_through(self):
        _, talk = cloud.talk_for_claude([
            {"role": "user", "content": "hola"},
            {"role": "assistant", "content": "dime"},
            {"role": "user", "content": "que hora es"},
        ])
        self.assertEqual([m["role"] for m in talk], ["user", "assistant", "user"])

    def test_a_tool_call_and_its_result_share_an_id(self):
        """Lo que mas importa: si no coinciden, la API rechaza la peticion."""
        _, talk = cloud.talk_for_claude([
            {"role": "user", "content": "abre el bloc"},
            {"role": "assistant", "content": "voy",
             "tool_calls": [{"function": {"name": "abrir", "arguments": {"que": "bloc"}}}]},
            {"role": "tool", "name": "abrir", "content": "Abierto."},
        ])
        bloques = talk[1]["content"]
        uso = [b for b in bloques if b["type"] == "tool_use"][0]
        resultado = talk[2]["content"][0]
        self.assertEqual(uso["id"], resultado["tool_use_id"])
        self.assertEqual(uso["name"], "abrir")
        self.assertEqual(uso["input"], {"que": "bloc"})
        self.assertEqual(resultado["type"], "tool_result")

    def test_several_results_travel_in_one_message(self):
        """Repartirlos le ensena al modelo a dejar de pedir cosas en paralelo."""
        _, talk = cloud.talk_for_claude([
            {"role": "user", "content": "mira y abre"},
            {"role": "assistant", "content": "",
             "tool_calls": [{"function": {"name": "mirar", "arguments": {}}},
                            {"function": {"name": "abrir", "arguments": {"que": "bloc"}}}]},
            {"role": "tool", "name": "mirar", "content": "Un escritorio."},
            {"role": "tool", "name": "abrir", "content": "Abierto."},
        ])
        self.assertEqual(len(talk), 3, "los dos resultados tienen que ir juntos")
        self.assertEqual(len(talk[2]["content"]), 2)
        usos = [b["id"] for b in talk[1]["content"] if b["type"] == "tool_use"]
        self.assertEqual([r["tool_use_id"] for r in talk[2]["content"]], usos,
                         "cada resultado contra SU llamada, en el mismo orden")

    def test_an_assistant_turn_with_no_text_sends_no_empty_block(self):
        """Un bloque de texto vacio es un 400."""
        _, talk = cloud.talk_for_claude([
            {"role": "user", "content": "abre"},
            {"role": "assistant", "content": "",
             "tool_calls": [{"function": {"name": "abrir", "arguments": {}}}]},
            {"role": "tool", "name": "abrir", "content": "ok"},
        ])
        self.assertEqual([b["type"] for b in talk[1]["content"]], ["tool_use"])

    def test_two_rounds_of_tools_do_not_reuse_ids(self):
        """Dos tandas con el mismo id serian dos resultados para una llamada."""
        _, talk = cloud.talk_for_claude([
            {"role": "user", "content": "haz dos cosas"},
            {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "a", "arguments": {}}}]},
            {"role": "tool", "name": "a", "content": "ok"},
            {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "b", "arguments": {}}}]},
            {"role": "tool", "name": "b", "content": "ok"},
        ])
        primero = [b["id"] for b in talk[1]["content"] if b["type"] == "tool_use"][0]
        segundo = [b["id"] for b in talk[3]["content"] if b["type"] == "tool_use"][0]
        self.assertNotEqual(primero, segundo)

    def test_the_same_conversation_gives_the_same_ids(self):
        """Ids deterministas: si cambian, cambian los bytes y la cache falla."""
        hablado = [
            {"role": "user", "content": "abre"},
            {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "abrir", "arguments": {}}}]},
            {"role": "tool", "name": "abrir", "content": "ok"},
        ]
        self.assertEqual(cloud.talk_for_claude(hablado), cloud.talk_for_claude(hablado))

    def test_it_never_starts_with_the_assistant(self):
        """Claude lo rechaza. Pasa si lo hablado se recorta por un turno de ALPHA."""
        _, talk = cloud.talk_for_claude([
            {"role": "assistant", "content": "te decia"},
            {"role": "user", "content": "sigue"},
        ])
        self.assertEqual(talk[0]["role"], "user")

    def test_a_failed_tool_is_still_answered(self):
        """Dejar una llamada sin resultado es un 400 en la vuelta siguiente."""
        _, talk = cloud.talk_for_claude([
            {"role": "user", "content": "abre marte"},
            {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "abrir", "arguments": {}}}]},
            {"role": "tool", "name": "abrir", "content": "No encuentro ese programa."},
        ])
        self.assertEqual(talk[2]["content"][0]["content"], "No encuentro ese programa.")

    def test_every_tool_use_has_a_result(self):
        """La regla entera, dicha de una vez, sobre una conversacion larga."""
        _, talk = cloud.talk_for_claude([
            {"role": "user", "content": "venga"},
            {"role": "assistant", "content": "voy",
             "tool_calls": [{"function": {"name": "a", "arguments": {}}},
                            {"function": {"name": "b", "arguments": {}}}]},
            {"role": "tool", "name": "a", "content": "1"},
            {"role": "tool", "name": "b", "content": "2"},
            {"role": "assistant", "content": "ya esta"},
        ])
        usos, resultados = set(), set()
        for message in talk:
            for block in message["content"] if isinstance(message["content"], list) else ():
                if block["type"] == "tool_use":
                    usos.add(block["id"])
                if block["type"] == "tool_result":
                    resultados.add(block["tool_use_id"])
        self.assertEqual(usos, resultados)


class AnswerTests(unittest.TestCase):
    def test_text_comes_back_as_text(self):
        texto, pedidas = cloud.said_by_claude([{"type": "text", "text": "Son las tres."}])
        self.assertEqual(texto, "Son las tres.")
        self.assertEqual(pedidas, [])

    def test_a_tool_request_comes_back_as_a_pair(self):
        texto, pedidas = cloud.said_by_claude([
            {"type": "text", "text": "Voy"},
            {"type": "tool_use", "id": "x", "name": "abrir", "input": {"que": "bloc"}},
        ])
        self.assertEqual(texto, "Voy")
        self.assertEqual(pedidas, [("abrir", {"que": "bloc"})])

    def test_thinking_blocks_are_ignored_not_read_as_the_answer(self):
        """Con estos modelos el pensamiento no se puede apagar y llega vacio."""
        texto, _ = cloud.said_by_claude([
            {"type": "thinking", "thinking": ""},
            {"type": "text", "text": "Listo."},
        ])
        self.assertEqual(texto, "Listo.")


class SpentTests(unittest.TestCase):
    def test_what_a_round_costs_in_dollars(self):
        got = cloud.spent({"input_tokens": 1_000_000, "output_tokens": 0,
                           "cache_read_input_tokens": 0,
                           "cache_creation_input_tokens": 0}, "claude-sonnet-5-6")
        self.assertAlmostEqual(got["usd"], 2.00, places=4)

    def test_the_cache_is_what_makes_it_cheap(self):
        """Un millon leido de cache cuesta la veinteava parte en Sonnet."""
        caro = cloud.spent({"input_tokens": 1_000_000}, "claude-sonnet-5-6")["usd"]
        barato = cloud.spent({"cache_read_input_tokens": 1_000_000}, "claude-sonnet-5-6")["usd"]
        self.assertAlmostEqual(barato, caro / 20, places=4)

    def test_an_unknown_field_does_not_break_the_count(self):
        """La API anade campos: se leen por nombre, no comparando el objeto."""
        got = cloud.spent({"input_tokens": 10, "algo_nuevo": "?"}, "claude-haiku-5-5")
        self.assertGreater(got["usd"], 0)

    def test_every_offered_model_has_a_price(self):
        for name in cloud.CLOUD:
            self.assertIn(name, cloud.PRICES, f"{name} se ofrece y no tiene precio")
        self.assertIn(cloud.DEFAULT, cloud.PRICES)


class KeyTests(unittest.TestCase):
    def test_a_key_of_the_wrong_shape_is_refused_before_saving(self):
        from motor.contracts import Problem
        with self.assertRaises(Problem) as caught:
            cloud.save_key("hola")
        self.assertEqual(caught.exception.code, "KEY_SHAPE")

    def test_an_empty_key_is_refused(self):
        from motor.contracts import Problem
        with self.assertRaises(Problem) as caught:
            cloud.save_key("   ")
        self.assertEqual(caught.exception.code, "KEY_EMPTY")

    def test_the_key_is_never_in_what_alpha_reports(self):
        """Ni el gasto ni el estado pueden llevar la clave dentro."""
        got = cloud.spent({"input_tokens": 1}, cloud.DEFAULT)
        self.assertNotIn("key", " ".join(str(k) for k in got))


if __name__ == "__main__":
    unittest.main()
