import unittest

from survival import evaluate_report


class SurvivalGateTests(unittest.TestCase):
    def report(self, **updates):
        data = {
            "valid_folds": 10,
            "positive_oos_folds": 7,
            "average_oos_return_pct": 1.5,
            "worst_oos_drawdown_pct": -12.0,
        }
        data.update(updates)
        return data

    def test_promising_paper_report_passes_but_never_authorizes_live(self):
        result = evaluate_report(self.report())
        self.assertEqual(result["status"], "SURVIVES_PAPER_GATE")
        self.assertTrue(result["profit_is_simulated"])
        self.assertFalse(result["realized_cash_profit"])
        self.assertFalse(result["live_trading_authorized"])

    def test_losses_fail_gate(self):
        result = evaluate_report(self.report(average_oos_return_pct=-2.0))
        self.assertEqual(result["status"], "REJECTED_PAPER_GATE")

    def test_too_few_folds_fail_gate(self):
        result = evaluate_report(self.report(valid_folds=4, positive_oos_folds=4))
        self.assertFalse(result["checks"]["enough_out_of_sample_folds"])

    def test_drawdown_over_limit_fails_gate(self):
        result = evaluate_report(self.report(worst_oos_drawdown_pct=-25.0))
        self.assertFalse(result["checks"]["drawdown_within_limit"])

    def test_invalid_fold_counts_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_report(self.report(valid_folds=3, positive_oos_folds=4))

    def test_non_finite_metrics_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_report(self.report(average_oos_return_pct=float("nan")))

    def test_missing_metrics_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_report({"valid_folds": 5})


if __name__ == "__main__":
    unittest.main()
