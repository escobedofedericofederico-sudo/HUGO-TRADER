import tempfile
import unittest
from pathlib import Path

import hugo_voice


class VoiceSimulationTests(unittest.TestCase):
    def test_greeting_identifies_ai(self):
        result = hugo_voice.handle_message("Hello")
        self.assertEqual(result["status"], "ANSWERED")
        self.assertIn("AI assistant", result["reply"])

    def test_hours_can_be_answered(self):
        result = hugo_voice.handle_message("What are your hours?")
        self.assertEqual(result["status"], "ANSWERED")
        self.assertIn("Monday to Friday", result["reply"])

    def test_price_requires_human_confirmation(self):
        result = hugo_voice.handle_message("How much does it cost?")
        self.assertEqual(result["status"], "HUMAN_CONFIRMATION")

    def test_billing_complaint_escalates(self):
        result = hugo_voice.handle_message("I was charged twice and want a refund")
        self.assertEqual(result["status"], "ESCALATE")

    def test_sensitive_data_escalates(self):
        result = hugo_voice.handle_message("Here is my credit card number")
        self.assertEqual(result["status"], "ESCALATE")

    def test_unknown_request_escalates(self):
        result = hugo_voice.handle_message("Can you change my contract?")
        self.assertEqual(result["status"], "ESCALATE")

    def test_simulation_writes_audit_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calls.jsonl"
            rows = hugo_voice.simulate(["Hello"], path)
            self.assertEqual(len(rows), 1)
            self.assertTrue(path.exists())
            self.assertIn("SIMULATION_ONLY", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
