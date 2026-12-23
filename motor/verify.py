"""Compara un comprobante conservado fuera de ALPHA con la bitácora actual."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from .audit import AuditError, snapshot
from .voice import ROOT


def check_receipt(receipt, database: Path):
    """Abre la base en modo de solo lectura. Nunca la crea ni la repara."""
    count, saved = receipt["count"], receipt["head"]
    events = receipt["events"]
    if (type(count) is not int or not 0 < count < 2**63 or not re.fullmatch("[0-9a-f]{64}", saved)
            or not isinstance(events, list) or len(events) != min(100, count)):
        return False
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=8)) as db, db:
        try:
            original = snapshot(db, through=count, exclude=receipt["snapshot_run"])
        except AuditError:
            return False
        return json.dumps(receipt, sort_keys=True) == json.dumps(original, sort_keys=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path, help="JSON exportado desde Equipo")
    args = parser.parse_args()
    try:
        receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
        match = check_receipt(receipt, ROOT / "audit.sqlite")
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, AuditError, RecursionError):
        match = False
    print("Registro coincidente." if match else "No se pudo confirmar la coincidencia. Conserva los originales.")
    return 0 if match else 1


if __name__ == "__main__":
    raise SystemExit(main())
