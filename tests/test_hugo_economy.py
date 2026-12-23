import tempfile
import unittest
from pathlib import Path
from hugo_economy import allocate_profit, contribute, record_expense, record_sale, report, set_reserve_target, trading_readiness

class HugoEconomyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Path(self.tmp.name) / "economy.json"
    def tearDown(self):
        self.tmp.cleanup()
    def test_sale_tracks_net_profit_after_cost_and_fees(self):
        record_sale(self.ledger, "100000", "40000", "5000")
        result = report(self.ledger)
        self.assertEqual(result["available"], "55000.00")
        self.assertEqual(result["unallocated_profit"], "55000.00")
    def test_contribution_is_not_profit(self):
        contribute(self.ledger, "50000")
        result = report(self.ledger)
        self.assertEqual(result["available"], "50000.00")
        self.assertEqual(result["unallocated_profit"], "0.00")
        self.assertEqual(result["cumulative_net_profit"], "0.00")
    def test_expense_cannot_spend_protected_buckets(self):
        contribute(self.ledger, "1000")
        with self.assertRaises(ValueError):
            record_expense(self.ledger, "1001")
    def test_trading_gets_nothing_until_reserve_target_is_met(self):
        set_reserve_target(self.ledger, "50000")
        record_sale(self.ledger, "100000")
        allocate_profit(self.ledger)
        result = report(self.ledger)
        self.assertEqual(result["reserve"], "70000.00")
        self.assertEqual(result["trading"], "0.00")
        self.assertEqual(result["business_growth"], "30000.00")
    def test_trading_gate_never_authorizes_live_orders(self):
        set_reserve_target(self.ledger, "100")
        record_sale(self.ledger, "100000")
        allocate_profit(self.ledger)
        result = trading_readiness(self.ledger, min_trading_capital="1000")
        self.assertEqual(result["status"], "PAPER_RESEARCH_ONLY")
        self.assertFalse(result["live_trading_authorized"])
        self.assertFalse(result["orders_placed"])
        self.assertEqual(result["max_risk_budget_per_trade"], "100.00")
    def test_invalid_amount_is_rejected(self):
        with self.assertRaises(ValueError): record_sale(self.ledger, "-1")
        with self.assertRaises(ValueError): contribute(self.ledger, "NaN")

if __name__ == "__main__":
    unittest.main()
