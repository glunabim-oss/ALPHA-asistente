"""Los comprobantes deben seguir siendo útiles después de nuevas operaciones."""
from pathlib import Path
import tempfile
import unittest
import uuid

from motor.audit import Audit
from motor.verify import check_receipt


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.log = Audit(Path(temp.name))
        self.log.append(uuid.uuid4().hex, "open", "START", "RECEIVED", 0)
        self.receipt = self.log.report()

    def test_new_events_do_not_invalidate_older_receipts(self):
        self.log.append(uuid.uuid4().hex, "open", "START", "RECEIVED", 0)
        self.assertTrue(check_receipt(self.receipt, self.log.path))

    def test_replaced_history_is_detected_with_external_receipt(self):
        other = Audit(self.log.path.parent / "otro")
        other.append(uuid.uuid4().hex, "open", "START", "RECEIVED", 0)
        self.assertFalse(check_receipt(self.receipt, other.path))

    def test_changed_export_is_detected(self):
        self.receipt["events"][0]["elapsed_ms"] += 20
        self.assertFalse(check_receipt(self.receipt, self.log.path))
