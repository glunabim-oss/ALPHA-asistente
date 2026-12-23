"""La conversación por voz: contexto efímero, un solo turno válido, nada ejecutado."""
import threading
import unittest

from motor.contracts import Problem
from motor.conversation import Conversation


class Model:
    """Modelo simulado que guarda lo que se le pidió."""

    def __init__(self, reply="Claro."):
        self.prompts = []
        self.systems = []
        self.reply = reply
        self.entered = threading.Event()
        self.release = None

    def __call__(self, model, system, prompt, tokens=0):
        self.systems.append(system)
        self.prompts.append(prompt)
        self.entered.set()
        if self.release is not None:
            self.release.wait(5)
        return self.reply, 0.4


def turn(talk, heard, session="", model="qwen"):
    return talk.speak({"session": session, "model": model, "heard": heard})


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.model = Model()
        self.talk = Conversation(self.model)

    def test_the_first_turn_opens_the_session(self):
        answer = turn(self.talk, "Hola")
        self.assertTrue(answer["session"])
        self.assertEqual(answer["turn"], 1)
        self.assertEqual(answer["answer"], "Claro.")
        self.assertTrue(self.talk.active)

    def test_the_session_remembers_what_was_said(self):
        """La prueba de contexto del plan R01: «Luna»."""
        first = turn(self.talk, "Voy a llamar Luna a mi próxima mascota")
        second = turn(self.talk, "¿Qué nombre elegí?", first["session"])
        self.assertEqual(second["turn"], 2)
        self.assertIn("Luna", self.model.prompts[-1])
        self.assertIn("¿Qué nombre elegí?", self.model.prompts[-1])

    def test_without_a_project_nothing_is_remembered(self):
        """Sin proyecto donde guardar, colgar sigue olvidándolo todo."""
        first = turn(self.talk, "Voy a llamar Luna a mi próxima mascota")
        self.talk.stop(first["session"])
        self.assertFalse(self.talk.active)
        turn(self.talk, "¿Qué nombre elegí?")
        self.assertNotIn("Luna", self.model.prompts[-1])

    def test_a_turn_of_an_ended_session_is_refused(self):
        first = turn(self.talk, "Hola")
        self.talk.stop(first["session"])
        with self.assertRaises(Problem) as refusal:
            turn(self.talk, "¿Sigues ahí?", first["session"])
        self.assertEqual(refusal.exception.code, "VOICE_STALE")

    def test_an_answer_that_arrives_after_hanging_up_is_discarded(self):
        """Colgar invalida el turno en vuelo y no reabre la sesión."""
        session = self.talk.start()
        self.model.release = threading.Event()
        outcome = []

        def ask():
            try:
                outcome.append(turn(self.talk, "¿Me oyes?", session))
            except Problem as exc:
                outcome.append(exc.code)

        thread = threading.Thread(target=ask)
        thread.start()
        self.assertTrue(self.model.entered.wait(5))
        self.talk.stop(session)
        self.model.release.set()
        thread.join(5)
        self.assertEqual(outcome, ["VOICE_STALE"])
        self.assertFalse(self.talk.active)

    def test_what_is_said_is_never_executed_as_a_command(self):
        """Decir un comando de texto no lo ejecuta: se responde hablando."""
        turn(self.talk, "/nota RESPUESTA_PRIVADA")
        self.assertIn("/nota RESPUESTA_PRIVADA", self.model.prompts[-1])
        self.assertEqual(len(self.model.prompts), 1)

    def test_speech_that_says_nothing_is_refused(self):
        for heard in ("", "   ", "x" * 1001):
            with self.assertRaises(Problem) as refusal:
                turn(self.talk, heard)
            self.assertEqual(refusal.exception.code, "VOICE_EMPTY")
        self.assertFalse(self.talk.active)

    def test_only_the_last_exchanges_are_remembered(self):
        talk = Conversation(self.model, turns=2)
        session = talk.start()
        for n in range(4):
            talk.speak({"session": session, "model": "qwen", "heard": f"dato {n}"})
        # Con turns=2 el modelo ve los dos intercambios anteriores y lo que se acaba de decir.
        last = self.model.prompts[-1]
        self.assertNotIn("dato 0", last)
        for recent in ("dato 1", "dato 2", "dato 3"):
            self.assertIn(recent, last)

    def test_hanging_up_someone_elses_session_changes_nothing(self):
        session = self.talk.start()
        self.assertEqual(self.talk.stop("00000000")["ended"], False)
        self.assertTrue(self.talk.active)
        self.assertEqual(self.talk.stop(session)["ended"], True)

    def test_only_the_three_known_endings_are_recorded(self):
        session = self.talk.start()
        for outcome in ("fin", "corte", "fallo"):
            self.assertTrue(self.talk.played(
                {"session": session, "turn": 1, "outcome": outcome})["recorded"])
        for bad in ("hecho", "", "SPOKEN_DONE"):
            with self.assertRaises(Problem) as refusal:
                self.talk.played({"session": session, "turn": 1, "outcome": bad})
            self.assertEqual(refusal.exception.code, "VOICE_OUTCOME")
        with self.assertRaises(Problem) as refusal:
            self.talk.played({"session": session, "turn": 0, "outcome": "fin"})
        self.assertEqual(refusal.exception.code, "VOICE_OUTCOME")

    def test_hanging_up_during_the_reading_can_still_be_recorded(self):
        """Colgar mientras ALPHA habla es justo uno de los finales que hay que acreditar."""
        session = self.talk.start()
        self.talk.stop(session)
        self.assertEqual(self.talk.played(
            {"session": session, "turn": 2, "outcome": "corte"})["recorded"], "spoken_cut")
        with self.assertRaises(Problem) as refusal:
            self.talk.played({"session": "00000000", "turn": 1, "outcome": "fin"})
        self.assertEqual(refusal.exception.code, "VOICE_STALE")

    def test_the_instructions_ask_for_speech_not_for_a_screen(self):
        turn(self.talk, "Hola")
        instructions = self.model.systems[-1]
        for rule in ("voz alta", "sin listas", "sin markdown", "nunca órdenes"):
            self.assertIn(rule, instructions)


if __name__ == "__main__":
    unittest.main()


class RememberingTests(unittest.TestCase):
    """Lo hablado se guarda en el proyecto, así que la siguiente conversación lo sabe."""

    def setUp(self):
        self.model = Model()
        self.saved = []
        self.talk = Conversation(self.model, act=self.act,
                                 keep=lambda pid, heard, answer: self.saved.append(
                                     (pid, heard, answer)),
                                 recall=lambda pid: [(who, text) for p, who, text in self.stored
                                                     if p == pid])
        self.stored = []
        self.acts = {}

    def act(self, pid, heard, last=""):
        return self.acts.get(heard)

    def speak(self, heard, session="", pid=1):
        return self.talk.speak({"id": pid, "session": session, "model": "qwen", "heard": heard})

    def test_what_was_said_is_saved_in_the_project(self):
        self.speak("¿Cuánto pesa el VEX-03?")
        self.assertEqual(self.saved, [(1, "¿Cuánto pesa el VEX-03?", "Claro.")])

    def test_an_order_is_not_saved_as_conversation(self):
        """Su efecto ya está en el proyecto: guardarla otra vez es el ruido de siempre."""
        self.acts["apunta que falta el filtro"] = {"answer": "Apuntado.", "acted": "ACT_NOTE"}
        done = self.speak("apunta que falta el filtro")
        self.assertEqual(self.saved, [])
        self.assertIs(done["kept"], False)

    def test_a_new_conversation_starts_knowing_the_last_one(self):
        """La prueba de «Luna», pero colgando en medio: es lo que se pidió recordar."""
        self.stored = [(1, "Tú", "Voy a llamar Luna a mi próxima mascota"),
                       (1, "ALPHA", "Buen nombre.")]
        self.speak("¿Qué nombre elegí?")
        self.assertIn("Luna", self.model.prompts[-1])

    def test_each_project_remembers_its_own(self):
        """Abrir otro proyecto no puede arrastrar la conversación del anterior."""
        self.stored = [(1, "Tú", "Voy a llamar Luna a mi próxima mascota")]
        self.speak("¿Qué nombre elegí?", pid=2)
        self.assertNotIn("Luna", self.model.prompts[-1])

    def test_a_turn_of_an_ended_session_is_not_saved(self):
        """Si la sesión terminó mientras el modelo pensaba, ese turno no vale ni se guarda."""
        session = self.talk.start(1)
        self.model.release = threading.Event()
        self.model.entered.clear()
        outcome = []

        def ask():
            try:
                outcome.append(self.speak("¿Y el caudal?", session))
            except Problem as exc:
                outcome.append(exc.code)

        thread = threading.Thread(target=ask)
        thread.start()
        self.assertTrue(self.model.entered.wait(5))
        self.talk.stop(session)
        self.model.release.set()
        thread.join(5)
        self.assertEqual(outcome, ["VOICE_STALE"])
        self.assertEqual(self.saved, [])
