import json
import tempfile
import unittest
from pathlib import Path

from income_engine import Opportunity, append_payment, rank_opportunities


class IncomeEngineTests(unittest.TestCase):
    def test_rank_requires_legitimate_source_and_minimum_net(self):
        good = Opportunity("1", "Trabajo remoto", "Fuente oficial", 1500, 2,
                           expenses_ars=100, legitimate_source=True)
        unverified = Opportunity("2", "Oferta dudosa", "Desconocida", 5000, 1,
                                 legitimate_source=False)
        ranked = rank_opportunities([unverified, good], minimum_net_ars=1000)
        self.assertEqual(ranked[0]["id"], "1")
        self.assertTrue(ranked[0]["eligible"])
        self.assertFalse(ranked[1]["eligible"])

    def test_payment_ledger_appends_user_confirmed_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            entry = append_payment(path, "job-1", 1200, "receipt-001")
            self.assertEqual(entry["status"], "USER_CONFIRMED_RECEIVED")
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]["amount_ars"], 1200)


if __name__ == "__main__":
    unittest.main()
