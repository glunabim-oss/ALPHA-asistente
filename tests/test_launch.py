"""Abrir cosas del PC.

La regla que se prueba aquí: ALPHA no ejecuta lo que se le dice. Elige entre lo
que ya existe —un acceso directo instalado, la carpeta de un proyecto, una
dirección web— buscado antes de oír la frase.
"""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from motor.contracts import Problem          # noqa: E402
from motor.intents import read               # noqa: E402
from motor.launch import Thing, pick, resolve, web  # noqa: E402
from motor.projects import Projects          # noqa: E402

THINGS = [Thing("Revit 2024", "programa", "r.lnk"),
          Thing("Revit Viewer", "programa", "v.lnk"),
          Thing("Spotify", "programa", "s.lnk")]


class PickTests(unittest.TestCase):
    def test_the_whole_name_wins_over_a_longer_one(self):
        self.assertEqual(pick("revit 2024", THINGS).name, "Revit 2024")

    def test_accents_and_case_do_not_matter(self):
        self.assertEqual(pick("SPOTIFY", THINGS).name, "Spotify")

    def test_a_fragment_of_two_letters_opens_nothing(self):
        """«re» coincide con cualquier cosa. Abrir el programa equivocado es peor
        que decir que no se encontró."""
        self.assertIsNone(pick("re", THINGS))

    def test_something_that_is_not_there_opens_nothing(self):
        self.assertIsNone(pick("autocad", THINGS))


class WebTests(unittest.TestCase):
    def test_a_bare_domain_becomes_an_address(self):
        self.assertEqual(web("aemet.es").target, "https://aemet.es")

    def test_a_path_is_kept(self):
        self.assertEqual(web("youtube.com/watch").target, "https://youtube.com/watch")

    def test_a_program_name_is_not_a_website(self):
        self.assertIsNone(web("Revit"))
        self.assertIsNone(web("abre eso"))


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.projects = Projects(Path(self.tmp.name) / "a.sqlite")
        self.projects.set_folder(1, self.tmp.name)

    def test_a_project_folder_can_be_opened_by_its_name(self):
        found = resolve("Personal", self.projects)
        self.assertEqual((found.kind, found.target), ("carpeta", str(Path(self.tmp.name))))

    def test_asking_for_a_folder_never_reaches_a_program(self):
        """«abre la carpeta de Spotify» no debe lanzar Spotify."""
        with mock.patch("motor.launch.installed", return_value=THINGS):
            with self.assertRaises(Problem) as caught:
                resolve("Spotify", self.projects, "folder")
        self.assertEqual(caught.exception.code, "OPEN_NOT_FOUND")

    def test_what_is_not_installed_says_so_instead_of_running_it(self):
        with mock.patch("motor.launch.installed", return_value=[]):
            with self.assertRaises(Problem) as caught:
                resolve("formatea el disco", self.projects)
        self.assertEqual(caught.exception.status, 404)

    def test_an_empty_order_opens_nothing(self):
        with self.assertRaises(Problem):
            resolve("   ", self.projects)


class SpokenTests(unittest.TestCase):
    def test_opening_a_project_is_not_opening_a_program(self):
        """«abre» empieza las dos órdenes y no significan lo mismo."""
        self.assertEqual(read("Abre el proyecto Torre Norte").kind, "project_open")
        self.assertEqual(read("Abre Revit").kind, "open")

    def test_the_article_is_not_part_of_the_name(self):
        self.assertEqual(read("Arranca el AutoCAD").text, "AutoCAD")

    def test_a_folder_is_asked_for_as_a_folder(self):
        said = read("Abre la carpeta de Torre Norte")
        self.assertEqual((said.scope, said.text), ("folder", "Torre Norte"))

    def test_an_order_that_names_nothing_is_not_an_order(self):
        self.assertIsNone(read("Abre eso"))


if __name__ == "__main__":
    unittest.main()


class CannotOpenTests(unittest.TestCase):
    """Que el sistema no pueda abrirlo es corriente: un acceso directo a un
    programa desinstalado, una carpeta en un disco desconectado."""

    def test_the_system_refusing_is_a_message_not_a_crash(self):
        from motor.launch import open_thing
        with mock.patch("motor.launch.subprocess.Popen", side_effect=FileNotFoundError):
            with mock.patch("motor.launch.sys.platform", "linux"):
                with self.assertRaises(Problem) as caught:
                    open_thing(Thing("Revit", "programa", "r.lnk"))
        self.assertEqual(caught.exception.code, "OPEN_FAILED")
        self.assertIn("Revit", str(caught.exception))


class ComputeTests(unittest.TestCase):
    """Qué formato de número admite la tarjeta. Preguntarlo en vez de
    suponerlo: pedir float16 a una tarjeta que no lo hace revienta al
    transcribir, no al cargar, que es donde cuesta entender por qué.
    Idea tomada de OpenJarvis (Apache 2.0), citado en NOTICE."""

    def ask(self, allowed, wanted="float16"):
        from motor import audio
        fake = mock.Mock(get_supported_compute_types=lambda device: allowed)
        with mock.patch.dict("sys.modules", {"ctranslate2": fake}):
            return audio.kind("cuda", wanted)

    def test_what_the_card_admits_is_used(self):
        self.assertEqual(self.ask({"float16", "float32"}), "float16")

    def test_an_old_card_gets_what_it_can_do(self):
        self.assertEqual(self.ask({"float32", "int8"}), "float32")

    def test_without_the_library_it_keeps_what_was_asked(self):
        from motor import audio
        with mock.patch.dict("sys.modules", {"ctranslate2": None}):
            self.assertEqual(audio.kind("cuda", "float16"), "float16")

    def test_a_card_that_admits_nothing_known_keeps_what_was_asked(self):
        self.assertEqual(self.ask({"raro"}), "float16")
