"""Qué entiende ALPHA de lo que se le dice. Sin servidor, sin modelo, sin disco."""
import unittest

from motor.intents import normalize, numbers, read, tokens


def said(text):
    found = read(text)
    return (found.kind, found.values, found.text) if found else None


class NumberTests(unittest.TestCase):
    def spoken(self, text):
        return numbers(tokens(normalize(text)[0]))

    def test_digits_never_merge_with_each_other(self):
        """«1395 300 300» son tres números, no uno de siete cifras."""
        self.assertEqual(self.spoken("1395 300 300"), [1395, 300, 300])

    def test_words_build_one_number(self):
        self.assertEqual(self.spoken("mil trescientos noventa y cinco"), [1395])
        self.assertEqual(self.spoken("dos mil quinientos"), [2500])
        self.assertEqual(self.spoken("ciento veinte"), [120])
        self.assertEqual(self.spoken("cien"), [100])
        self.assertEqual(self.spoken("veinticinco"), [25])

    def test_a_separator_closes_the_number(self):
        self.assertEqual(self.spoken("trescientos por trescientos"), [300, 300])

    def test_decimals_arrive_as_dictated(self):
        self.assertEqual(self.spoken("4,31"), [4.31])


class IntentTests(unittest.TestCase):
    def test_the_article_un_is_not_the_number_one(self):
        """«un ducto de 1395…» no puede convertirse en 1, 1395, 300."""
        kind, values, _ = said("velocidad de un ducto de 1395 metros cúbicos "
                               "por hora y 300 por 300")
        self.assertEqual((kind, values), ("duct", (1395.0, 300.0, 300.0)))

    def test_the_same_order_dictated_in_words(self):
        kind, values, _ = said("dime la velocidad del conducto mil trescientos noventa y "
                               "cinco por trescientos por trescientos")
        self.assertEqual((kind, values), ("duct", (1395.0, 300.0, 300.0)))

    def test_velocity_without_a_duct_is_conversation(self):
        """«la velocidad del viento» no es una orden; que la conteste el modelo."""
        self.assertIsNone(said("cuál es la velocidad del viento hoy"))

    def test_a_duct_without_its_numbers_asks_for_them(self):
        self.assertEqual(said("velocidad del ducto, no recuerdo las medidas")[0], "duct_short")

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

    def test_plain_conversation_is_not_an_order(self):
        for text in ("qué tal estás", "explícame qué es un VEX", "", "   ",
                     "gracias, eso era todo"):
            self.assertIsNone(said(text), text)


if __name__ == "__main__":
    unittest.main()
