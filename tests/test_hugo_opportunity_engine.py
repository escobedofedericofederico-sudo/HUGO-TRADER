import json
import tempfile
import unittest
from pathlib import Path

from hugo_opportunity_engine import evaluate, build_report


class OpportunityEngineTests(unittest.TestCase):
    def test_estimates_net_and_hourly_without_claiming_income(self):
        item = evaluate({
            "id": "a", "title": "Spanish data entry", "url": "https://example.org/task",
            "budget": "5000", "fees": "500", "costs": "250",
            "estimated_hours": "2", "currency": "ARS",
        })
        self.assertEqual(item["estimated_net"], "4250")
        self.assertEqual(item["estimated_net_per_hour"], "2125.00")
        self.assertEqual(item["status"], "READY_FOR_HUMAN_REVIEW")
        self.assertEqual(item["decision"], "DRAFT_ONLY")

    def test_flags_money_mule_and_blocks(self):
        item = evaluate({
            "id": "b", "title": "Assistant", "description": "receive and forward money",
            "url": "https://example.org/job", "budget": "50000", "estimated_hours": "2",
        })
        self.assertIn("risk_flag", item["blockers"])
        self.assertEqual(item["status"], "INCOMPLETE_OR_BLOCKED")

    def test_blocks_missing_computer(self):
        item = evaluate({
            "id": "c", "title": "Excel operator", "url": "https://example.org/job",
            "budget": "5000", "estimated_hours": "2",
            "required_equipment": ["computer"],
        })
        self.assertIn("computer", item["missing_equipment"])
        self.assertEqual(item["status"], "INCOMPLETE_OR_BLOCKED")

    def test_nonpositive_net_is_blocked(self):
        item = evaluate({
            "id": "d", "title": "Task", "url": "https://example.org/task",
            "budget": "1000", "fees": "1000", "estimated_hours": "1",
        })
        self.assertIn("non_positive_net", item["blockers"])

    def test_report_deduplicates_and_never_claims_payments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "input.json"
            target = root / "report.json"
            source.write_text(json.dumps([
                {"id": "x", "title": "Task", "url": "https://example.org",
                 "budget": "1000", "estimated_hours": "1"},
                {"id": "x", "title": "Duplicate", "url": "https://example.org",
                 "budget": "2000", "estimated_hours": "1"},
            ]), encoding="utf-8")
            result = build_report(source, target)
            self.assertEqual(result["unique_opportunities"], 1)
            self.assertEqual(result["payments_received"], 0)
            self.assertEqual(json.loads(target.read_text())["applications_sent"], 0)


if __name__ == "__main__":
    unittest.main()
