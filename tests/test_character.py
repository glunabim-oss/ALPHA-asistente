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

    def test_it_mentions_everything_it_learned(self):
        from motor.actions import HELP
        said = HELP.lower()
        for what, word in (("abrir cosas", "abro"), ("el equipo", "volumen"),
                           ("la pantalla", "pantalla"), ("internet", "wikipedia"),
                           ("pendientes", "pendientes"), ("apuntes", "apunto"),
                           ("buscar", "busco"), ("proyectos", "proyecto"),
                           ("repetir", "repito"), ("redactar", "redacto")):
            self.assertIn(word, said, "no dice nada de " + what)

    def test_it_still_fits_in_a_spoken_answer(self):
        # Se lee en voz alta: a unos 15 caracteres por segundo, 350 son ~23 s.
        # Más que eso es un discurso, y nadie espera a oírlo entero.
        from motor.actions import HELP
        self.assertLessEqual(len(HELP), 350,
                             "la ayuda se ha vuelto un discurso: %d caracteres"
                             % len(HELP))

    def test_it_still_says_what_it_will_not_do_dictated(self):
        from motor.actions import HELP
        self.assertIn("dictados", HELP)
