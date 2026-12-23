"""Leer un documento. Si no se puede leer con seguridad, se dice y no se guarda:
un documento mal leído entra luego en las respuestas como si fuera tuyo."""
import tempfile
import unittest
import zipfile
from io import BytesIO
from pathlib import Path

from motor.contracts import Problem
from motor.document import word
from motor.memory import Memory, relevant
from motor.papers import TEXT_LIMIT, read
from motor.projects import Projects

ESPEC = "Los filtros son F7 y los cambia Bovone.\nCaudal nominal 1395 m3/h."


class ReadingTests(unittest.TestCase):
    def test_it_reads_a_real_word_file(self):
        text = read(word("ESPEC VEX-03", ESPEC))
        self.assertIn("Los filtros son F7 y los cambia Bovone.", text)
        self.assertIn("Caudal nominal 1395 m3/h.", text)

    def test_a_word_keeps_its_line_breaks(self):
        text = read(word("Acta", "Primera línea\nSegunda línea"))
        self.assertIn("Primera línea\nSegunda línea", text)

    def test_it_reads_plain_text_however_windows_wrote_it(self):
        self.assertEqual(read("Nota\r\nSegunda".encode("cp1252")), "Nota\nSegunda")
        self.assertEqual(read("Nota\r\nSegunda".encode("utf-8")), "Nota\nSegunda")
        self.assertEqual(read("Señal".encode("utf-8-sig")), "Señal")
        self.assertEqual(read("Señal".encode("cp1252")), "Señal")

    def test_a_pdf_is_refused_by_name(self):
        """Media lectura de un PDF sería texto falso con cara de tuyo."""
        with self.assertRaises(Problem) as caught:
            read(b"%PDF-1.7\n1 0 obj")
        self.assertEqual(caught.exception.code, "PAPER_PDF")
        self.assertIn("Word", str(caught.exception))

    def test_what_is_not_a_document_is_refused(self):
        for data, code in ((b"", "PAPER_EMPTY"), (b"\x00\x01\x02 binario", "PAPER_KIND"),
                           (b"PK\x03\x04 pero no un word", "PAPER_KIND")):
            with self.assertRaises(Problem) as caught:
                read(data)
            self.assertEqual(caught.exception.code, code, data)

    def test_a_zip_that_is_not_a_word_is_refused(self):
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w") as bundle:
            bundle.writestr("hola.txt", "no soy un word")
        with self.assertRaises(Problem) as caught:
            read(buffer.getvalue())
        self.assertEqual(caught.exception.code, "PAPER_KIND")

    def test_a_word_without_text_is_refused(self):
        """El Word que escribe ALPHA nunca va vacío: lleva su encabezado. Uno de fuera sí."""
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w") as bundle:
            bundle.writestr("word/document.xml",
                            '<?xml version="1.0"?><w:document><w:body><w:p/>'
                            "</w:body></w:document>")
        with self.assertRaises(Problem) as caught:
            read(buffer.getvalue())
        self.assertEqual(caught.exception.code, "PAPER_EMPTY")

    def test_a_huge_file_is_cut_not_refused(self):
        text = read(("línea de texto\n" * 40000).encode())
        self.assertLessEqual(len(text), TEXT_LIMIT)


class KeepingTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.projects = Projects(Path(self.folder.name))
        self.torre = self.projects.create("Torre Norte")["project"]["id"]

    def keep(self, name="ESPEC_VEX-03.docx"):
        out = self.projects.add_paper(self.torre, name, read(word("ESPEC VEX-03", ESPEC)))
        return out["papers"][0]

    def test_a_kept_document_shows_its_day_and_its_size(self):
        row = self.keep()
        self.assertEqual(row["name"], "ESPEC_VEX-03.docx")
        self.assertEqual(row["day"], "hoy")
        self.assertGreater(row["size"], 40)

    def test_a_question_reaches_what_the_document_says(self):
        """Para eso se guarda: si no entra en las respuestas, es un cajón."""
        self.keep()
        hits = relevant(Memory(self.projects), "¿Qué filtros lleva el VEX-03?")
        self.assertTrue(hits)
        self.assertIn("F7", " ".join(hit["text"] for hit in hits))
        self.assertIn("el documento «ESPEC_VEX-03.docx»",
                      [hit["where"] for hit in hits])

    def test_an_empty_document_is_not_kept(self):
        with self.assertRaises(Problem):
            self.projects.add_paper(self.torre, "vacío.txt", "   ")

    def test_removing_one_cannot_reach_another_project(self):
        which = self.keep()["id"]
        with self.assertRaises(Problem):
            self.projects.drop_paper(1, which)
        self.assertEqual(len(self.projects.open(self.torre)["papers"]), 1)
        self.assertEqual(self.projects.drop_paper(self.torre, which)["papers"], [])

    def test_removing_the_project_removes_its_documents(self):
        self.keep()
        self.projects.remove(self.torre)
        with self.projects.connection() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM papers").fetchone()[0], 0)

    def test_a_document_travels_in_the_backup(self):
        self.keep()
        everything = self.projects.everything()
        torre = [row for row in everything if row["name"] == "Torre Norte"][0]
        self.assertIn("Los filtros son F7", torre["papers"][0]["body"])
