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

    def test_no_launcher_calls_plain_python(self):
        """«python» a secas no arranca en Windows: abre la tienda de Microsoft.

        COMPROBAR_TODO.cmd buscaba un venv que no existe y caía justo en eso.
        Habría dado doce fallos por el motivo equivocado, en la herramienta que
        existe precisamente para no tener que adivinar.

        Hay dos Python legítimos y cada uno tiene su sitio: el del sistema, que
        encuentra motor\\python.cmd y deja en %ALPHAPY%, y el del entorno de voz,
        donde viven Whisper y el motor de habla. Lo que no vale es ninguno de
        los dos.

        Se mira la PRIMERA palabra de cada línea, que es lo que se ejecuta.
        Buscar «python» en todo el texto daba falsos positivos: la palabra
        dentro de un mensaje, y «%ALPHAPY:python.exe=pythonw.exe%», que es una
        sustitución de variable.
        """
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        malos = ("python", "python.exe", "python3", "py")
        for cmd in sorted(list(root.glob("*.cmd")) + list((root / "motor").glob("*.cmd"))):
            for line in cmd.read_bytes().decode("ascii", "replace").splitlines():
                words = line.strip().split()
                if not words:
                    continue
                first = words[0].lower().strip('"')
                if first in ("call", "start", "if", "for", "rem", "echo"):
                    continue                  # No es la orden: es su envoltorio.
                self.assertNotIn(first, malos,
                                 "%s ejecuta «%s» sin ruta: %s"
                                 % (cmd.name, first, line.strip()[:60]))

    def test_the_launchers_are_readable_on_a_windows_console(self):
        """Sin tildes ni eñes: la consola de Windows no las pinta bien."""
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        for cmd in sorted(list(root.glob("*.cmd")) + list((root / "motor").glob("*.cmd"))):
            raw = cmd.read_bytes()
            self.assertTrue(all(byte < 128 for byte in raw),
                            "%s tiene caracteres que la consola no pinta" % cmd.name)
            self.assertEqual(raw.count(b"\r\n"), raw.count(b"\n"),
                             "%s tiene finales de linea de Unix" % cmd.name)
