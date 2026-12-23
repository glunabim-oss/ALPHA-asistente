"""Que lo que ALPHA necesita para arrancar llegue de verdad al PC de alguien.

Esto nace de un fallo caro. `motor/voz-alpha.wav` es la voz de ALPHA: sin ese
audio el motor de voz no arranca. Pero `.gitignore` tenía `*.wav`, puesto para
que las grabaciones de nadie acaben en el repositorio, y se llevó por delante
el único WAV que ES el programa.

Aquí todas las pruebas pasaban, porque el archivo existe en la máquina donde se
escribe. En el ZIP que descarga la gente no estaba, y la instalación fallaba
**al final**, después de nueve gigas.

De ahí la regla: un archivo que el código abre por su nombre tiene que estar
versionado. Si no, funciona en el sitio donde se escribió y en ningún otro.
"""

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Lo que el programa abre por su nombre y no genera él: datos que viajan con él.
DATA = re.compile(r'with_name\(\s*"([^"]+\.(?:wav|ico|png|json|txt))"\s*\)')


def tracked():
    """Lo que git lleva. Vacío si no hay git: entonces no hay nada que exigir."""
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, text=True,
                             capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return set(out.stdout.split())


class ShippedTests(unittest.TestCase):
    def setUp(self):
        self.tracked = tracked()
        if self.tracked is None:
            self.skipTest("sin git: no hay nada que comprobar")

    def test_the_voice_of_alpha_travels_with_it(self):
        voice = ROOT / "motor" / "voz-alpha.wav"
        self.assertTrue(voice.is_file(), "falta el audio de la voz")
        self.assertIn("motor/voz-alpha.wav", self.tracked,
                      "la voz de ALPHA no está versionada: no llegaría al ZIP")

    def test_the_voice_is_not_empty(self):
        voice = ROOT / "motor" / "voz-alpha.wav"
        self.assertGreater(voice.stat().st_size, 100_000,
                           "un audio de referencia vacío da una voz plana")
        self.assertEqual(voice.read_bytes()[:4], b"RIFF", "no es un WAV")

    def test_every_data_file_the_code_opens_is_versioned(self):
        # No es solo la voz: cualquier dato que el código abra por su nombre.
        missing = []
        for source in sorted((ROOT / "motor").glob("*.py")):
            for name in DATA.findall(source.read_text(encoding="utf-8")):
                relative = "motor/" + name
                if (ROOT / relative).is_file() and relative not in self.tracked:
                    missing.append(relative)
        self.assertEqual(missing, [],
                         "el código los abre, pero no viajan con él")

    def test_the_installer_asks_for_the_build_and_not_just_the_number(self):
        # pip mira solo el numero: con un torch 2.6.0 de procesador ya puesto,
        # pedir "torch==2.6.0" del indice de CUDA le parece satisfecho.
        cmd = (ROOT / "ACTIVAR_VOZ_NATURAL.cmd").read_text(encoding="ascii")
        self.assertIn("torch==!TORCH!+%%I", cmd)
        self.assertNotRegex(cmd, r"torch==!TORCH!\s", "pide el número a secas")
