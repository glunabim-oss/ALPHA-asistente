"""Cómo habla ALPHA, y cuánto cuesta decírselo.

Dos cosas distintas se vigilan aquí:

  1. Que las reglas de carácter estén. Un modelo de 8B sin ellas contesta
     «¡Claro, Gabriel! Con mucho gusto…», que es justo lo que suena a robot.
  2. Que el prompt no engorde. Cada carácter que se le manda es tiempo que
     tarda en contestar, y hablando eso se nota. Sin un tope, estas reglas
     crecen sin que nadie lo note hasta que la conversación va lenta.
"""

import unittest

from motor.agent import RULES
from motor.conversation import INSTRUCTIONS

# Medido en MOONBIM: una vuelta del modelo son ~690 ms. El prompt entra en cada
# una, así que el presupuesto es deliberado, no un número redondo cualquiera.
VOICE_BUDGET = 900
LOOP_BUDGET = 1100


class CharacterTests(unittest.TestCase):
    def test_no_butler_openers(self):
        for prompt, what in ((INSTRUCTIONS, "la voz"), (RULES, "el bucle")):
            self.assertIn("claro", prompt.lower(), what)
            self.assertIn("mucho gusto", prompt.lower(), what)

    def test_it_is_told_not_to_repeat_the_question(self):
        for prompt in (INSTRUCTIONS, RULES):
            self.assertIn("repitas la pregunta", prompt.lower())

    def test_not_knowing_is_said_plainly(self):
        for prompt in (INSTRUCTIONS, RULES):
            self.assertIn("sin rodeos", prompt.lower())

    def test_the_name_is_not_for_every_sentence(self):
        for prompt in (INSTRUCTIONS, RULES):
            self.assertIn("nombre", prompt.lower())


class BudgetTests(unittest.TestCase):
    def test_the_voice_prompt_stays_small(self):
        self.assertLessEqual(
            len(INSTRUCTIONS), VOICE_BUDGET,
            "el prompt de voz ha crecido: cada carácter es tiempo en cada frase")

    def test_the_loop_prompt_stays_small(self):
        self.assertLessEqual(
            len(RULES), LOOP_BUDGET,
            "las reglas del bucle han crecido, y entran en cada vuelta")

    def test_the_voice_prompt_has_no_markdown(self):
        # Se lee en voz alta: un guion o un asterisco se oyen.
        for mark in ("**", "- ", "* ", "#"):
            self.assertNotIn(mark, INSTRUCTIONS, mark)


class HelpTests(unittest.TestCase):
    """«Qué sabes hacer» tiene que estar al día, y caber en una respuesta.

    Esto se quedó atrás dos días seguidos: ALPHA aprendió a abrir programas, a
    mandar en el equipo, a mirar la pantalla y a salir a internet, y seguía
    contestando lo de antes. Que lo diga mal es peor que no decirlo.
    """

    def test_nothing_it_can_do_is_left_out(self):
        # Antes esto exigía que la frase hablada las recitara todas, y por eso
        # se llenó: 338 caracteres, 23 segundos, sin sitio para la siguiente.
        # Lo que importa no es que quepan en una frase, sino que no se quede
        # nada fuera entre la frase y el detalle.
        from motor.actions import HELP, HELP_MORE
        said = (HELP + " " + " ".join(HELP_MORE.values())).lower()
        for what, word in (("abrir cosas", "abro"), ("el equipo", "volumen"),
                           ("la pantalla", "pantalla"), ("internet", "wikipedia"),
                           ("pendientes", "pendiente"), ("apuntes", "apunto"),
                           ("buscar", "busco"), ("proyectos", "proyecto"),
                           ("reuniones", "reunión"), ("redactar", "redacto")):
            self.assertIn(word, said, "no dice nada de " + what)

    def test_the_spoken_answer_got_short(self):
        # El punto del cambio: deja de ser un discurso. 200 caracteres son unos
        # 13 segundos, que es lo que alguien aguanta de una respuesta hablada.
        from motor.actions import HELP
        self.assertLessEqual(len(HELP), 200,
                             "vuelve a ser una lista: %d caracteres" % len(HELP))

    def test_each_group_answers_on_its_own(self):
        from motor.actions import HELP_MORE
        from motor.intents import HELP_GROUPS
        for name, marks in HELP_GROUPS:
            self.assertTrue(marks, "el grupo «%s» no lo despierta nada" % name)
            self.assertLessEqual(len(HELP_MORE[name]), 220,
                                 "el detalle de «%s» es un discurso: %d"
                                 % (name, len(HELP_MORE[name])))

    def test_the_groups_it_names_are_the_groups_it_can_detail(self):
        # Reconocer el grupo vive en intents.py y contestarlo en actions.py. Si
        # se separan, una frase entra como ayuda y luego no hay qué contestar.
        from motor.actions import HELP, HELP_MORE
        from motor.intents import HELP_GROUPS
        self.assertEqual([name for name, _ in HELP_GROUPS], list(HELP_MORE))
        self.assertIn("Cinco cosas", HELP)
        self.assertEqual(len(HELP_MORE), 5)

    def test_asking_about_a_group_gives_that_group(self):
        from motor.actions import HELP_MORE, Actions
        from motor.intents import HELP_GROUPS, Intent
        acts = Actions(None)
        for name, marks in HELP_GROUPS:
            got = acts._help(1, Intent("help", text=marks[0]))
            self.assertEqual(got["answer"], HELP_MORE[name],
                             "«%s» no lleva a %s" % (marks[0], name))

    def test_a_normal_question_is_not_hijacked(self):
        # «Explícame qué es un VEX» era una pregunta sobre ALPHA mientras bastó
        # la apertura. Hace falta además que nombre un grupo, y «explícame» se
        # cayó de las aperturas: es la más normal para preguntar otra cosa.
        from motor.intents import read
        for frase in ("explícame qué es un VEX",
                      "cuéntame de la obra de Bovone",
                      "háblame del caudal que me pidieron"):
            got = read(frase)
            self.assertNotEqual(getattr(got, "kind", None), "help",
                                "«%s» se tomó como pregunta sobre ALPHA" % frase)

    def test_asking_in_general_gives_the_groups(self):
        from motor.actions import HELP, Actions
        from motor.intents import Intent
        self.assertEqual(Actions(None)._help(1, Intent("help", text="que sabes hacer"))["answer"],
                         HELP)



    def test_it_still_says_what_it_will_not_do_dictated(self):
        from motor.actions import HELP
        self.assertIn("dictados", HELP)
