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
        set_reserve_target(self.ledger, "80000")
        record_sale(self.ledger, "100000")
        allocate_profit(self.ledger)
        result = report(self.ledger)
        self.assertEqual(result["reserve"], "80000.00")
        self.assertEqual(result["trading"], "8000.00")
        self.assertEqual(result["business_growth"], "12000.00")
    def test_trading_gate_never_authorizes_live_orders(self):
        set_reserve_target(self.ledger, "100")
        record_sale(self.ledger, "100000")
        allocate_profit(self.ledger)
        result = trading_readiness(self.ledger, min_trading_capital="1000")
        self.assertEqual(result["status"], "PAPER_RESEARCH_ONLY")
        self.assertFalse(result["live_trading_authorized"])
        self.assertFalse(result["orders_placed"])
        self.assertEqual(result["max_risk_budget_per_trade"], "199.80")
    def test_losses_must_be_recovered_before_profit_is_allocated(self):
        contribute(self.ledger, "20000")
        record_sale(self.ledger, "1000", "5000")
        record_sale(self.ledger, "10000")
        result = report(self.ledger)
        self.assertEqual(result["loss_carryforward"], "0.00")
        self.assertEqual(result["unallocated_profit"], "6000.00")
        self.assertEqual(result["cumulative_net_profit"], "6000.00")
    def test_new_loss_reduces_undistributed_profit_before_carrying_forward(self):
        contribute(self.ledger, "20000")
        record_sale(self.ledger, "10000")
        record_sale(self.ledger, "1000", "5000")
        result = report(self.ledger)
        self.assertEqual(result["unallocated_profit"], "6000.00")
        self.assertEqual(result["loss_carryforward"], "0.00")
    def test_cumulative_profit_can_be_negative_after_a_realized_loss(self):
        contribute(self.ledger, "20000")
        record_sale(self.ledger, "1000", "5000")
        result = report(self.ledger)
        self.assertEqual(result["cumulative_net_profit"], "-4000.00")
        self.assertEqual(result["loss_carryforward"], "4000.00")
    def test_sale_loss_cannot_make_cash_negative(self):
        with self.assertRaises(ValueError):
            record_sale(self.ledger, "1000", "5000")
    def test_invalid_amount_is_rejected(self):
        with self.assertRaises(ValueError): record_sale(self.ledger, "-1")
        with self.assertRaises(ValueError): contribute(self.ledger, "NaN")

if __name__ == "__main__":
    unittest.main()
