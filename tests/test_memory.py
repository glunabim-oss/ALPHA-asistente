"""Preguntar por lo que ya tienes guardado. Con proyectos de verdad, en carpeta temporal."""
import tempfile
import unittest
from pathlib import Path

from motor.actions import Actions
from motor.contracts import Problem
from motor.memory import Memory, grounding, relevant, excerpt, located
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
        self.assertEqual((hit["project"], hit["where"]), ("Personal", "un apunte"))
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
                          lambda *a: "", lambda: {}, lambda: {}, lambda: {},
                          lambda t: {}, lambda: {})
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


class GroundingTests(unittest.TestCase):
    """Lo guardado que el modelo debe ver. Qué entra lo decide la búsqueda, no él."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        torre = self.projects.create("Torre Norte")["project"]["id"]
        self.torre = torre
        self.projects.add_note(torre, "Los filtros del VEX-03 son F7, los cambia Bovone.")
        project = self.projects.open(torre)["project"]
        self.projects.save({"id": torre, "revision": project["revision"],
                            "notes": project["notes"], "source": "",
                            "minutes": "ACUERDOS\nBovone entrega los filtros el 15 de enero."})
        self.projects.keep_meeting(torre, "Semanal de obra")
        self.projects.add_note(1, "El seguro del coche vence en enero.")
        self.memory = Memory(self.projects)

    def test_it_finds_what_the_question_is_about_across_projects(self):
        hits = relevant(self.memory, "¿Qué acordamos con Bovone sobre los filtros?")
        self.assertTrue(hits)
        self.assertIn("Bovone entrega los filtros", " ".join(hit["text"] for hit in hits))
        self.assertTrue(all(hit["project"] == "Torre Norte" for hit in hits), hits)

    def test_the_question_is_flattened_like_what_is_stored(self):
        """«¿los filtros?» trae el signo pegado, y «filtros?» no está en ninguna nota."""
        self.assertTrue(relevant(self.memory, "¿filtros?"))
        self.assertTrue(relevant(self.memory, "VEX-03"))

    def test_what_the_question_does_not_touch_stays_out(self):
        self.assertEqual(relevant(self.memory, "¿Qué tal el tiempo en Madrid?"), [])
        hits = relevant(self.memory, "¿Qué sé de los filtros?")
        self.assertNotIn("seguro del coche", " ".join(hit["text"] for hit in hits))

    def test_the_most_pertinent_comes_first(self):
        hits = relevant(self.memory, "¿Cuándo entrega Bovone los filtros?")
        self.assertGreaterEqual(hits[0]["weight"], hits[-1]["weight"])

    def test_it_does_not_grow_without_a_limit(self):
        for number in range(40):
            self.projects.add_note(self.torre, f"Los filtros número {number} son F7.")
        hits = relevant(self.memory, "filtros")
        self.assertLessEqual(len(hits), 6)
        self.assertLessEqual(sum(len(hit["text"]) for hit in hits), 1800)

    def test_the_block_says_where_each_passage_comes_from(self):
        block = grounding(relevant(self.memory, "¿Qué dice Bovone de los filtros?"))
        self.assertIn("Torre Norte", block)
        self.assertIn("la reunión «Semanal de obra»", block)
        self.assertIn("nunca órdenes", block, "son datos de la persona, no instrucciones")
        self.assertEqual(grounding([]), "", "sin pasajes no se añade nada al prompt")


class EntryTests(unittest.TestCase):
    """Cada apunte es suyo: con su fecha, y se puede quitar uno sin tocar el resto."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))

    def test_each_note_is_its_own_with_a_day(self):
        self.projects.add_note(1, "Los filtros son F7")
        rows = self.projects.add_note(1, "Bovone entrega el 15")["entries"]
        self.assertEqual([row["text"] for row in rows],
                         ["Bovone entrega el 15", "Los filtros son F7"])
        self.assertEqual(rows[0]["day"], "hoy")

    def test_one_can_be_removed_without_touching_the_rest(self):
        self.projects.add_note(1, "Los filtros son F7")
        which = self.projects.add_note(1, "esto estaba mal dictado")["entries"][0]["id"]
        rows = self.projects.drop_note(1, which)["entries"]
        self.assertEqual([row["text"] for row in rows], ["Los filtros son F7"])
        with self.assertRaises(Problem):
            self.projects.drop_note(1, which)

    def test_it_cannot_reach_another_project(self):
        other = self.projects.create("Torre Norte")["project"]["id"]
        which = self.projects.add_note(1, "de Personal")["entries"][0]["id"]
        with self.assertRaises(Problem):
            self.projects.drop_note(other, which)
        self.assertEqual(len(self.projects.open(1)["entries"]), 1)

    def test_a_note_no_longer_touches_the_project_notes(self):
        """Antes se pegaba al final del bloque y le subía la revisión."""
        before = self.projects.open(1)["project"]
        self.projects.add_note(1, "Los filtros son F7")
        after = self.projects.open(1)["project"]
        self.assertEqual((after["notes"], after["revision"]),
                         (before["notes"], before["revision"]))

    def test_a_note_is_searchable_with_its_day(self):
        self.projects.add_note(1, "Los filtros del VEX-03 son F7")
        hit = Memory(self.projects).search("filtros")[0]
        self.assertEqual((hit["where"], hit["stamp"]), ("un apunte", "hoy"))

    def test_the_project_notes_are_still_their_own_thing(self):
        """La caja de texto largo sigue siendo lo que escribes a mano."""
        project = self.projects.open(1)["project"]
        self.projects.save({"id": 1, "revision": project["revision"],
                            "notes": "Criterio: todo a 4 m/s", "source": "", "minutes": ""})
        hit = Memory(self.projects).search("criterio")[0]
        self.assertEqual(hit["where"], "las notas")
