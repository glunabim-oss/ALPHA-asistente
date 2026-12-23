"""Preguntar por lo que ya tienes guardado. Con proyectos de verdad, en carpeta temporal."""
import tempfile
import unittest
from pathlib import Path

from motor.actions import Actions
from motor.memory import Memory, excerpt, located
from motor.projects import Projects
from motor.services import Assistant, Engines


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        self.memory = Memory(self.projects)
        self.actions = Actions(self.projects)
        self.projects.add_note(1, "Cambiar el VEX-03 antes del viernes")
        self.other = self.projects.create("Torre Norte")["project"]["id"]
        self.projects.add_note(self.other, "Pedir cotización a Hidrotec")

    def test_a_note_is_found_with_its_project_and_place(self):
        """Encontrar sin saber de dónde sale no sirve: hay que poder contrastarlo."""
        hit, = self.memory.search("VEX-03")
        self.assertEqual((hit["project"], hit["where"]), ("Personal", "las notas"))
        self.assertIn("viernes", hit["text"])

    def test_the_search_crosses_every_project(self):
        """«¿Dónde apunté lo de Hidrotec?» es la pregunta: no se sabe en qué proyecto está."""
        hit, = self.memory.search("Hidrotec")
        self.assertEqual(hit["project"], "Torre Norte")

    def test_accents_hyphens_and_case_do_not_matter(self):
        """Dictado llega «vex 03» y escrito «VEX-03»: tiene que encontrarse igual."""
        for asked in ("vex 03", "VEX 03", "vex-03"):
            self.assertTrue(self.memory.search(asked), asked)
        self.assertTrue(self.memory.search("cotizacion"))

    def test_what_was_said_is_searchable_and_dated(self):
        self.projects.add_turn(1, "El caudal del VEX-03 sube a 1500", "Anotado.")
        found = [h for h in self.memory.search("1500") if h["where"] == "lo que dijiste"]
        self.assertTrue(found)
        self.assertTrue(found[0]["stamp"], "un pasaje de lo hablado tiene que decir cuándo fue")

    def test_a_scrap_of_a_word_is_not_a_search(self):
        """Buscar «de» devolvería el proyecto entero y no diría nada."""
        self.assertEqual(self.memory.search("de"), [])

    def test_the_excerpt_lands_on_the_match_in_a_long_note(self):
        """Aplanar cambia la longitud: sin mapa de posiciones el pasaje sale de otro sitio."""
        filler = "palabra " * 60
        self.projects.add_note(1, filler + "acuerdo con Bovone sobre el sellado " + filler)
        hit, = self.memory.search("Bovone")
        self.assertIn("Bovone", hit["text"])
        self.assertIn("sellado", hit["text"])

    def test_nothing_found_says_so_plainly(self):
        done = self.actions.run(1, "qué apunté sobre el ascensor")
        self.assertEqual(done["acted"], "ACT_SEARCH")
        self.assertIn("No encontré nada", done["answer"])

    def test_the_spoken_answer_names_where_each_passage_came_from(self):
        done = self.actions.run(1, "qué sé de Hidrotec")
        self.assertEqual(done["acted"], "ACT_SEARCH")
        self.assertIn("Torre Norte", done["answer"])
        self.assertNotIn("\n", done["answer"], "lo que se lee en voz alta va en una sola línea")

    def test_reading_the_notes_is_still_reading_the_notes(self):
        """«Léeme las notas» repasa; «qué apunté sobre X» busca. No pueden confundirse."""
        self.assertEqual(self.actions.run(1, "léeme las notas")["acted"], "ACT_NOTES")
        self.assertEqual(self.actions.run(1, "qué apunté sobre el VEX")["acted"], "ACT_SEARCH")

    def test_the_position_map_survives_flattening(self):
        line = "Revisar el VEX-03 (está dañado) el lunes"
        flat, source = located(line)
        self.assertEqual(line[source[flat.find("vex 03")]:][:6], "VEX-03")
        self.assertTrue(excerpt(line, source[flat.find("danado")]).startswith("Revisar"))


class SearchDoesNotFeedItselfTests(unittest.TestCase):
    """Buscar sobre lo guardado puede acabar encontrándose a sí mismo."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        engines = Engines(lambda: {}, lambda model: {}, lambda *a: ("Lo del VEX-03 va bien.", 0.0),
                          lambda *a: "", lambda: {})
        self.alpha = Assistant(self.projects, engines)
        self.projects.add_note(1, "Cambiar el VEX-03 el viernes")

    def search(self):
        return self.alpha.chat({"id": 1, "question": "/busca VEX-03", "model": "q"})["answer"]

    def test_searching_twice_finds_the_same_thing(self):
        """Si la búsqueda se guardara, la siguiente encontraría la anterior y así sin fin."""
        first = self.search()
        self.assertEqual(self.search(), first)
        self.assertEqual(self.search(), first)

    def test_a_command_is_not_something_you_said(self):
        """«/nota X» ya dejó X en las notas; devolverlo dos veces es ruido."""
        self.alpha.chat({"id": 1, "question": "/nota Revisar el VEX-03 el lunes", "model": "q"})
        self.assertEqual(self.search().count("Revisar el VEX-03 el lunes"), 1)

    def test_the_dump_of_the_notes_is_not_a_hit(self):
        """La respuesta de /notas son todas las notas: aparecería en cualquier búsqueda."""
        self.alpha.chat({"id": 1, "question": "/notas", "model": "q"})
        self.assertEqual(self.search().count("Cambiar el VEX-03 el viernes"), 1)

    def test_real_conversation_is_searchable(self):
        """Quitar los comandos no puede llevarse por delante lo que sí es conversación."""
        self.alpha.chat({"id": 1, "question": "¿y el VEX-03 qué tal va?", "model": "q"})
        found = self.search()
        self.assertIn("lo que dijiste", found)
        self.assertIn("lo que respondió ALPHA", found)

    def test_the_answer_says_it_was_not_recorded(self):
        """La interfaz recarga el hilo del servidor: sin este aviso borraría la búsqueda."""
        asked = self.alpha.chat({"id": 1, "question": "/busca VEX-03", "model": "q"})
        self.assertIs(asked["kept"], False)
        kept = self.alpha.chat({"id": 1, "question": "/nota Pintar la sala", "model": "q"})
        self.assertIs(kept["kept"], True)
