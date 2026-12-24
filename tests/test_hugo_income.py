import tempfile
import unittest
from pathlib import Path

from hugo_income import approve_payment, record_payment, report


class IncomeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.ledger = self.root / "income.json"
        self.evidence = self.root / "receipt.txt"
        self.evidence.write_text("receipt reference: demo-only", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_record_is_not_counted_as_received_cash(self):
        record_payment(self.ledger, "tx-1", "1000", "Cliente", "Mercado Pago", self.evidence)
        result = report(self.ledger)
        self.assertEqual(result["pending_review"], 1)
        self.assertEqual(result["human_attested_total"], "0.00")
        self.assertFalse(result["provider_api_verified"])

    def test_approval_requires_explicit_confirmation(self):
        record_payment(self.ledger, "tx-1", "1000", "Cliente", "Mercado Pago", self.evidence)
        with self.assertRaises(ValueError):
            approve_payment(self.ledger, "tx-1")
        approved = approve_payment(self.ledger, "tx-1", confirm_received=True)
        self.assertEqual(approved["status"], "HUMAN_ATTESTED_RECEIVED")
        self.assertEqual(report(self.ledger)["human_attested_total"], "1000.00")

    def test_duplicate_transaction_is_rejected(self):
        record_payment(self.ledger, "tx-1", "1000", "Cliente", "Mercado Pago", self.evidence)
        with self.assertRaises(ValueError):
            record_payment(self.ledger, "tx-1", "1000", "Cliente", "Mercado Pago", self.evidence)

    def test_changed_evidence_blocks_approval(self):
        record_payment(self.ledger, "tx-1", "1000", "Cliente", "Mercado Pago", self.evidence)
        self.evidence.write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            approve_payment(self.ledger, "tx-1", confirm_received=True)

    def test_missing_evidence_is_rejected(self):
        with self.assertRaises(ValueError):
            record_payment(self.ledger, "tx-1", "1000", "Cliente", "Mercado Pago",
                           self.root / "missing.txt")


if __name__ == "__main__":
    unittest.main()
