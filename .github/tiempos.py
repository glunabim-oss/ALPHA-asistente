"""Cuanto tarda cada archivo de pruebas, de mas lento a mas rapido.

Existe porque en el primer CI las pruebas tardaron mas de 26 minutos en Windows
y 10 segundos en Linux, y no habia forma de saber donde se iba el tiempo: un
solo paso que o pasa o no pasa no dice nada. Esto lo deja en el registro
siempre, pase lo que pase.

Vive en .github/ porque esa carpeta es export-ignore: no viaja en el ZIP del
usuario.
"""

import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


SLOW = 2.0                 # Segundos a partir de los cuales una prueba se nombra.


class Slow(unittest.TextTestResult):
    """Nombra la prueba que empieza y las que tardan.

    Con el modulo como unidad mas pequena, una prueba lenta o colgada se
    esconde entre las otras cincuenta del archivo.
    """

    def startTest(self, test):
        self._began = time.monotonic()
        super().startTest(test)

    def stopTest(self, test):
        seconds = time.monotonic() - getattr(self, "_began", time.monotonic())
        if seconds >= SLOW:
            print("           %6.1f s  %s" % (seconds, test.id()), flush=True)
        super().stopTest(test)


def main():
    sys.path.insert(0, str(ROOT))
    loader = unittest.TestLoader()
    rows, failed = [], 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        name = "tests." + path.stem
        # El nombre, ANTES de correrlo. Con el nombre despues, un modulo que se
        # cuelga no sale en el registro y hay que deducir cual era por orden
        # alfabetico. Me paso: era test_window, que abria un cuadro de dialogo
        # modal y esperaba media hora a que alguien pulsara Aceptar.
        print("  ...      %-34s" % name, flush=True)
        began = time.monotonic()
        try:
            suite = loader.loadTestsFromName(name)
        except Exception as exc:                      # noqa: BLE001
            print("  NO CARGA %s: %s" % (name, exc), flush=True)
            failed += 1
            continue
        result = unittest.TextTestRunner(
            verbosity=0, resultclass=Slow,
            stream=open(__import__("os").devnull, "w", encoding="utf-8")).run(suite)
        seconds = time.monotonic() - began
        rows.append((seconds, name, suite.countTestCases(),
                     len(result.failures) + len(result.errors)))
        failed += len(result.failures) + len(result.errors)
        print("  %7.1f s  %-34s %4d pruebas%s"
              % (seconds, name, suite.countTestCases(),
                 "  <-- FALLA" if (result.failures or result.errors) else ""),
              flush=True)

    rows.sort(reverse=True)
    print("\n  Los cinco mas lentos:")
    for seconds, name, count, _ in rows[:5]:
        print("  %7.1f s  %-34s (%.2f s por prueba)"
              % (seconds, name, seconds / max(count, 1)))
    print("\n  Total: %.1f s en %d pruebas · %d fallos"
          % (sum(r[0] for r in rows), sum(r[2] for r in rows), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
