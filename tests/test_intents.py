"""Qué entiende ALPHA de lo que se le dice. Sin servidor, sin modelo, sin disco."""
import unittest

from motor.intents import read


def said(text):
    found = read(text)
    return (found.kind, found.values, found.text) if found else None


class IntentTests(unittest.TestCase):
    def test_a_note_keeps_the_text_exactly_as_dictated(self):
        """La nota se recorta del original: «VEX-03» no puede quedar en «vex 03»."""
        self.assertEqual(said("Apunta que hay que revisar el VEX-03 el lunes"),
                         ("note", (), "hay que revisar el VEX-03 el lunes"))
        self.assertEqual(said("Anota: pedir cotización a Hidrotec")[2],
                         "pedir cotización a Hidrotec")

    def test_a_note_may_speak_of_deleting_without_being_a_deletion(self):
        """Lo que manda es el verbo de la frase, no una palabra suelta."""
        self.assertEqual(said("apunta que hay que borrar el filtro del AHU-2")[0], "note")
        self.assertEqual(said("borra la conversación")[0], "guarded")
        self.assertEqual(said("ciérrate")[0], "guarded")

    def test_an_empty_note_asks_what_to_write(self):
        self.assertEqual(said("apunta")[0], "note_empty")

    def test_reading_the_notes(self):
        self.assertEqual(said("léeme las notas del proyecto")[0], "notes")
        self.assertEqual(said("qué notas tengo")[0], "notes")

    def test_the_project_name_loses_the_words_of_the_order(self):
        self.assertEqual(said("Abre el proyecto Torre Norte"), ("project_open", (), "Torre Norte"))
        self.assertEqual(said("cambia al proyecto Hospital Sur")[2], "Hospital Sur")
        self.assertEqual(said("en qué proyecto estoy")[0], "project_which")

    def test_asking_what_alpha_can_do(self):
        self.assertEqual(said("qué puedes hacer")[0], "help")
        self.assertEqual(said("ayuda")[0], "help")

    def test_asking_to_say_it_again(self):
        self.assertEqual(said("repite eso")[0], "repeat")
        self.assertEqual(said("dímelo otra vez")[0], "repeat")

    def test_plain_conversation_is_not_an_order(self):
        for text in ("qué tal estás", "explícame qué es un VEX", "", "   ",
                     "gracias, eso era todo"):
            self.assertIsNone(said(text), text)


if __name__ == "__main__":
    unittest.main()
