import tempfile
import unittest
from pathlib import Path

from income_engine import IncomeLedger, Opportunity, zero_upfront_candidates


class IncomeEngineTests(unittest.TestCase):
    def test_validates_money_and_confidence(self):
        with self.assertRaises(ValueError):
            Opportunity("Idea", "web", upfront_cost_ars=-1).validate()
        with self.assertRaises(ValueError):
            Opportunity("Idea", "web", confidence=1.1).validate()
        with self.assertRaises(ValueError):
            Opportunity(" ", "web").validate()

    def test_persists_opportunities_and_filters_zero_upfront(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = IncomeLedger(Path(tmp) / "income.sqlite3")
            free_id = ledger.add(Opportunity(
                "Social media posts", "local business", expected_revenue_ars=30000,
                variable_cost_ars=2000, confidence=0.5,
            ))
            paid_id = ledger.add(Opportunity(
                "Buy inventory", "supplier", upfront_cost_ars=10000,
                expected_revenue_ars=50000, variable_cost_ars=5000, confidence=0.9,
            ))
            self.assertGreater(free_id, 0)
            self.assertGreater(paid_id, free_id)
            candidates = zero_upfront_candidates(ledger.list())
            self.assertEqual([item.title for item in candidates], ["Social media posts"])
            self.assertAlmostEqual(candidates[0].estimated_net_ars, 28000)
            self.assertEqual(ledger.summary()["zero_upfront"], 1)

    def test_status_and_realized_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = IncomeLedger(Path(tmp) / "income.sqlite3")
            item_id = ledger.add(Opportunity(
                "Commission sale", "partner", expected_revenue_ars=12000,
                variable_cost_ars=2000,
            ))
            ledger.set_status(item_id, "won")
            report = ledger.summary()
            self.assertEqual(report["won"], 1)
            self.assertEqual(report["estimated_net_ars_for_won"], 10000)
            self.assertEqual(report["cash_received_ars"], 0)
            ledger.record_payment(item_id, 5000, "deposit already received")
            ledger.record_payment(item_id, 3000, "balance received")
            self.assertEqual(ledger.summary()["cash_received_ars"], 8000)
            with self.assertRaises(ValueError):
                ledger.record_payment(item_id, 0)
            with self.assertRaises(KeyError):
                ledger.record_payment(999, 1000)
            with self.assertRaises(KeyError):
                ledger.set_status(999, "lost")
            with self.assertRaises(ValueError):
                ledger.set_status(item_id, "paid")

    def test_rejects_non_finite_amounts(self):
        with self.assertRaises(ValueError):
            Opportunity("Idea", "web", expected_revenue_ars=float("nan")).validate()


if __name__ == "__main__":
    unittest.main()
