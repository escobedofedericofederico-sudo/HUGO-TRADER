import tempfile, unittest
from pathlib import Path
from hugo_business import load_catalog, listing, pricing, set_cost
class HugoBusinessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.path = Path(self.tmp.name) / "catalog.json"
        load_catalog(self.path)
    def tearDown(self): self.tmp.cleanup()
    def test_cost_is_required_before_profit_claim(self):
        self.assertEqual(pricing(self.path, "shorts")["status"], "COST_REQUIRED")
    def test_quote_accounts_for_fees_and_costs(self):
        set_cost(self.path, "shorts", "10000")
        result = pricing(self.path, "shorts", fee_pct="5", fixed_cost="1000", target_margin_pct="20")
        self.assertEqual(result["estimated_net_profit"], "17500.00")
        self.assertTrue(result["profitable_before_tax"])
    def test_listing_has_price_and_stock_prompt(self):
        text = listing(self.path, "zapatillas")
        self.assertIn("ARS 120.000", text); self.assertIn("disponibilidad", text)
    def test_negative_cost_rejected(self):
        with self.assertRaises(ValueError): set_cost(self.path, "shorts", "-1")
if __name__ == "__main__": unittest.main()
