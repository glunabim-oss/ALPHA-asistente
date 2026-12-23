"""El bucle de agente, hablando.

Lo que se vigila: que hablando se pueda hacer lo mismo que escribiendo, que el
carácter siga siendo el hablado, y que se pueda apagar — porque cuesta tiempo en
cada frase y el tiempo, hablando, se nota.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from motor.agent import Skill
from motor.conversation import INSTRUCTIONS, SPOKEN, Conversation
from motor.projects import Projects
from motor.services import Assistant, Engines


def engines(tools=None):
    return Engines(*([lambda *a, **k: {}] * 9), tools)


class SpokenStyleTests(unittest.TestCase):
    def test_it_keeps_the_spoken_character(self):
        self.assertIn("se lee en voz alta", SPOKEN)
        self.assertIn("sin markdown", SPOKEN)

    def test_it_gets_the_same_tool_discipline_as_writing(self):
        from motor.agent import RULES
        for rule in ("No inventes fechas", "Si una herramienta falla"):
            self.assertIn(rule, SPOKEN, rule)
            self.assertIn(rule, RULES, rule)

    def test_the_contradiction_is_gone(self):
        # Escribiendo se le decía «no afirmes haber ejecutado acciones». Hablando
        # SÍ las ejecuta: dejarlo sería pedirle que se contradiga.
        self.assertIn("no afirmes haber ejecutado", INSTRUCTIONS)
        self.assertNotIn("no afirmes haber ejecutado", SPOKEN)

    def test_it_has_a_place_for_the_facts(self):
        self.assertIn("{facts}", SPOKEN)
        self.assertNotIn("{owner}", SPOKEN)


class SpokenLoopTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.projects = Projects(root)
        self.rounds = []
        self.styles = []

        def tools(model, messages, offered, tokens=700):
            self.rounds.append(len(self.rounds))
            self.styles.append(messages[0]["content"])
            if len(self.rounds) == 1:
                return "", [("apuntar", {"texto": "los filtros son F7"})], 0.1
            return "Apuntado.", [], 0.1

        self.app = Assistant(self.projects, engines(tools))
        self.tools = tools

    def test_speaking_can_chain(self):
        out = self.app.think_aloud("qwen3:8b", 1, "apunta que los filtros son F7", "")
        self.assertEqual(len(self.rounds), 2, "no encadenó")
        self.assertIn("Apuntado", out["answer"])

    def test_the_prompt_it_gets_is_the_spoken_one(self):
        self.app.think_aloud("qwen3:8b", 1, "hola", "")
        self.assertIn("se lee en voz alta", self.styles[0])

    def test_a_failed_step_is_said_aloud_too(self):
        self.app.skills = {"apuntar": Skill(
            "escribir", "Falla", {"texto": {"type": "string"}}, ("texto",),
            lambda m, p, a: (_ for _ in ()).throw(
                __import__("motor.contracts", fromlist=["Problem"]).Problem(
                    "No se pudo.", "NOPE", 500)))}
        out = self.app.think_aloud("qwen3:8b", 1, "apunta algo", "")
        self.assertIn("No he podido", out["answer"])

    def test_it_reports_how_long_it_took(self):
        out = self.app.think_aloud("qwen3:8b", 1, "hola", "")
        self.assertIsInstance(out["elapsed"], int)


class SwitchTests(unittest.TestCase):
    """Que se pueda apagar, y que apagado la voz sea la de siempre."""

    def setUp(self):
        self.used = []
        self.on = True

        def complete(model, system, prompt, tokens):
            self.used.append("conversación")
            return "Contesto sin herramientas.", 120

        def reason(pid, model, heard, extra, history=()):
            self.used.append("bucle")
            return {"answer": "Con herramientas.", "asks": [], "failed": [],
                    "elapsed": 300}

        self.talk = Conversation(complete, act=lambda *a: None, reason=reason,
                                 tools_on=lambda: self.on)

    def _say(self):
        return self.talk.speak({"heard": "qué sabes de los filtros", "id": 1,
                                "session": "", "model": "qwen3:8b"})

    def test_on_by_default_it_uses_the_loop(self):
        self.assertEqual(self._say()["answer"], "Con herramientas.")
        self.assertEqual(self.used, ["bucle"])

    def test_off_it_is_the_conversation_of_always(self):
        self.on = False
        self.assertEqual(self._say()["answer"], "Contesto sin herramientas.")
        self.assertEqual(self.used, ["conversación"])

    def test_without_a_loop_wired_nothing_breaks(self):
        plain = Conversation(lambda m, s, p, t: ("Hola.", 100), act=lambda *a: None)
        self.assertEqual(plain.speak({"heard": "hola", "id": 1, "session": "",
                                      "model": "qwen3:8b"})["answer"], "Hola.")

    def test_a_recognised_order_never_reaches_the_model(self):
        # Las órdenes fijas siguen siendo instantáneas: ni bucle ni conversación.
        self.talk._act = lambda pid, heard, last: {"answer": "Subo el volumen.",
                                                   "acted": "ACT_PC", "kept": False}
        self.assertEqual(self._say()["answer"], "Subo el volumen.")
        self.assertEqual(self.used, [], "una orden fija pasó por el modelo")

    def test_what_needs_permission_travels_back_from_the_voice(self):
        asked = [{"tool": "quitar_pendiente", "tier": "pedir", "args": {}}]
        self.talk._reason = lambda pid, model, heard, extra, history=(): {
            "answer": "¿Lo quito?", "asks": asked, "failed": [], "elapsed": 200}
        self.assertEqual(self._say()["asks"], asked)


class EchoTests(unittest.TestCase):
    """El eco: ALPHA repetía tu frase palabra por palabra.

    La causa fue mía. Al bucle le llegaba la conversación entera metida en un
    solo mensaje de usuario, acabada en «ALPHA:». Eso es un prompt de
    autocompletar dentro de una API de chat, y lo que hace un modelo con eso es
    CONTINUAR la transcripción, no contestar.
    """

    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        self.sent = []

        def tools(model, messages, offered, tokens=700):
            self.sent.append(messages)
            return "Te escucho.", [], 0.1

        self.app = Assistant(Projects(root), engines(tools))

    def test_the_conversation_arrives_as_chat_turns(self):
        self.app.think_aloud("qwen3:8b", 1, "¿me escuchas?", "",
                             history=[("Tú", "hola"), ("ALPHA", "Dime.")])
        roles = [m["role"] for m in self.sent[0]]
        self.assertEqual(roles, ["system", "user", "assistant", "user"])
        self.assertEqual(self.sent[0][-1]["content"], "¿me escuchas?")

    def test_no_message_is_a_transcript_waiting_to_be_continued(self):
        self.app.think_aloud("qwen3:8b", 1, "¿me escuchas?", "",
                             history=[("Tú", "hola"), ("ALPHA", "Dime.")])
        for message in self.sent[0]:
            self.assertFalse(message["content"].rstrip().endswith("ALPHA:"),
                             "un mensaje acabado en «ALPHA:» pide que lo continúen")
            self.assertNotIn("Conversación hasta ahora:", message["content"])

    def test_with_no_history_it_is_just_the_question(self):
        self.app.think_aloud("qwen3:8b", 1, "¿qué hora es?", "")
        self.assertEqual([m["role"] for m in self.sent[0]], ["system", "user"])


class SpokenGroundingTests(unittest.TestCase):
    """Hablando no se recita lo guardado: se contesta."""

    def test_it_is_not_asked_to_cite_the_source_aloud(self):
        from motor.memory import grounding
        hits = [{"project": "Torre Norte", "where": "un apunte", "stamp": "",
                 "text": "los filtros son F7"}]
        # Escrito, citar está bien. Dicho, «en lo que dijiste del 23 de
        # diciembre a las 02:37» no es una respuesta: es un volcado.
        self.assertIn("Di de dónde lo sacas", grounding(hits))
        self.assertNotIn("Di de dónde lo sacas", grounding(hits, spoken=True))
        self.assertIn("No recites", grounding(hits, spoken=True))

    def test_what_is_already_in_the_conversation_is_not_handed_over_again(self):
        from motor.memory import grounding
        hits = [{"project": "Personal", "where": "lo que dijiste",
                 "stamp": "23/12 02:37", "text": "hola hola me escuchaste"},
                {"project": "Personal", "where": "lo que respondió ALPHA",
                 "stamp": "23/12 02:37", "text": "Hola hola me escuchaste."}]
        self.assertEqual(grounding(hits, spoken=True), "",
                         "repetirle lo ya conversado le invita a recitarlo")
        self.assertIn("hola hola", grounding(hits))
