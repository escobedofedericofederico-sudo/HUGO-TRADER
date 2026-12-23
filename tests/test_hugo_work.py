import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import hugo_work


class WorkTests(unittest.TestCase):
    def test_scores_relevant_job(self):
        score, hits, flags = hugo_work.score_job({
            "title": "Excel data entry assistant",
            "description": "Google Sheets spreadsheet cleanup",
            "url": "https://example.com/job/1",
            "budget": "USD 20",
        })
        self.assertGreaterEqual(score, 4)
        self.assertTrue(hits)
        self.assertFalse(flags)

    def test_rejects_money_mule_scam(self):
        score, _, flags = hugo_work.score_job({
            "title": "Remote assistant",
            "description": "receive and forward money via your bank account",
            "url": "https://example.com/job/2",
            "budget": "USD 500",
        })
        self.assertEqual(score, -100)
        self.assertIn("receive and forward money", flags)

    def test_blocks_computer_only_job_for_mobile_profile(self):
        status, missing = hugo_work.assess_feasibility({
            "title": "Excel assistant",
            "description": "Laptop required for this project",
        })
        self.assertEqual(status, "BLOCKED")
        self.assertEqual(missing, ["computer"])

    def test_allows_mobile_compatible_job(self):
        status, missing = hugo_work.assess_feasibility({
            "title": "Spanish customer support",
            "required_equipment": ["mobile_phone"],
        })
        self.assertEqual(status, "FEASIBLE")
        self.assertEqual(missing, [])

    def test_proposal_is_draft(self):
        text = hugo_work.make_proposal({"title": "Excel cleanup"}, ["excel"])
        self.assertIn("Excel cleanup", text)
        self.assertIn("Saludos.", text)


if __name__ == "__main__":
    unittest.main()
