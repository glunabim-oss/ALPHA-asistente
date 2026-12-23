"""La pantalla nueva: lo que se puede comprobar sin abrir una ventana.

Cada prueba vigila un fallo que solo se veria en el PC del usuario: un archivo
que la pagina pide y el servidor no sirve, una ruta que el puente llama y el
motor no tiene, o codigo dentro de la pagina que la politica de seguridad de
la ventana bloquea sin decir nada.
"""
import re
import struct
import unittest
from pathlib import Path

from motor.server import FILES

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"


def jpeg_size(data: bytes):
    """Ancho y alto de un JPEG, leidos de su cabecera."""
    if data[:2] != b"\xff\xd8":
        return None
    at = 2
    while at + 9 < len(data):
        if data[at] != 0xFF:
            return None
        marker = data[at + 1]
        length = struct.unpack(">H", data[at + 2:at + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[at + 5:at + 9])
            return width, height
        at += 2 + length
    return None


class ServedFilesTests(unittest.TestCase):
    def test_every_served_file_exists(self):
        for path, (name, _mime) in FILES.items():
            self.assertTrue((UI / name).is_file(), f"{path} sirve {name}, que no existe")

    def test_pages_only_ask_for_what_the_server_serves(self):
        """Un archivo que la pagina pide y no se sirve es un 404 que nadie ve."""
        for page in ("index.html", "panel.html"):
            html = (UI / page).read_text(encoding="utf-8")
            asked = re.findall(r'(?:src|href)="(/[^"#]*)"', html)
            self.assertTrue(asked, page)
            for path in asked:
                self.assertIn(path, FILES, f"{page} pide {path}")

    def test_the_face_only_loads_served_pictures(self):
        source = (UI / "cara.js").read_text(encoding="utf-8")
        pictures = re.findall(r"'(/[a-z0-9]+\.jpg)'", source)
        self.assertEqual(len(pictures), 4)
        for path in pictures:
            self.assertIn(path, FILES)
            self.assertEqual(FILES[path][1], "image/jpeg")

    def test_the_four_portraits_line_up(self):
        """Parpadear y hablar es cambiar trozos de una foto por los de otra.

        Si una de las cuatro tuviera otro tamaño, los ojos y la boca caerian
        fuera de sitio sin que nada fallara.
        """
        sizes = {name: jpeg_size((UI / name).read_bytes())
                 for name in ("rostro.jpg", "cerrados.jpg", "boca1.jpg", "boca2.jpg")}
        self.assertNotIn(None, sizes.values(), sizes)
        self.assertEqual(len(set(sizes.values())), 1, sizes)

    def test_both_pages_are_reachable_from_each_other(self):
        self.assertIn('href="/panel"', (UI / "index.html").read_text(encoding="utf-8"))
        self.assertIn('href="/"', (UI / "panel.html").read_text(encoding="utf-8"))


class WindowPolicyTests(unittest.TestCase):
    """La ventana se sirve con default-src 'self': nada escrito dentro de la pagina corre."""

    def test_the_new_page_carries_no_inline_code_or_style(self):
        html = (UI / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("<style", html)
        self.assertNotRegex(html, r"\sstyle=")
        self.assertNotRegex(html, r"\son[a-z]+=")
        for body in re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.S):
            self.assertEqual(body.strip(), "", "codigo dentro de la pagina")

    def test_scripts_never_embed_pictures(self):
        """Una imagen metida como data: la bloquea la misma politica."""
        for name in ("cara.js", "puente.js"):
            self.assertNotIn("data:image", (UI / name).read_text(encoding="utf-8"))

    def test_scripts_load_in_dependency_order(self):
        html = (UI / "index.html").read_text(encoding="utf-8")
        order = re.findall(r'<script defer src="(/[a-z]+\.js)"', html)
        self.assertEqual(order, ["/voice.js", "/talk.js", "/cara.js", "/puente.js"])


class BridgeContractTests(unittest.TestCase):
    """El puente solo puede llamar a lo que el motor tiene."""

    def test_every_route_the_bridge_calls_is_a_real_tool(self):
        bridge = (UI / "puente.js").read_text(encoding="utf-8")
        called = set(re.findall(r"api\('([a-z_]+)'", bridge))
        # talk.js llama a estas por su cuenta, a traves del mismo api().
        called |= set(re.findall(r"env\.api\('([a-z_]+)'", (UI / "talk.js").read_text(encoding="utf-8")))
        harness = (ROOT / "motor" / "harness.py").read_text(encoding="utf-8")
        tools = set(re.findall(r'^\s+"([a-z_]+)": Tool\(', harness, flags=re.M))
        self.assertGreater(len(called), 10)
        self.assertEqual(called - tools, set(), "rutas que el motor no tiene")

    def test_every_id_the_bridge_uses_is_on_the_page(self):
        bridge = (UI / "puente.js").read_text(encoding="utf-8")
        html = (UI / "index.html").read_text(encoding="utf-8")
        have = set(re.findall(r'\bid="([^"]+)"', html))
        used = set(re.findall(r"\$\('([A-Za-z]+)'\)", bridge))
        self.assertGreater(len(used), 6)
        self.assertEqual(used - have, set(), "el puente busca algo que la pagina no tiene")

    def test_the_face_takes_its_canvas_from_the_page(self):
        self.assertIn('id="nucleo"', (UI / "index.html").read_text(encoding="utf-8"))
        self.assertIn("getElementById('nucleo')", (UI / "cara.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
