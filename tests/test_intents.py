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
        """«un caudal de 500 CFM» no puede leerse como 1 y luego 500."""
        found = read("cuántos metros cúbicos por hora son un caudal de 500 CFM")
        self.assertAlmostEqual(found.values[0], 849.5055)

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

    def test_units_are_brought_to_one_and_the_same(self):
        """500 CFM son 849,5 m³/h: la cifra se guarda ya convertida."""
        found = read("cuántos metros cúbicos por hora son 500 CFM")
        self.assertEqual((found.kind, found.unit, found.factor), ("convert", "flow", 1.0))
        self.assertAlmostEqual(found.values[0], 849.5055)
        presion = read("500 pascales cuántos milímetros de columna de agua son")
        self.assertEqual((presion.values[0], presion.factor), (500.0, 9.80665))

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
