import json
import tempfile
import unittest
from pathlib import Path

from hugo.autonomy import ACTIONS, _parse_decision, run_cycle


class AutonomyTests(unittest.TestCase):
    def test_rejects_unknown_action(self):
        result = _parse_decision('{"action":"run_shell","reason":"x","next_task":"x"}')
        self.assertEqual(result["action"], "rest")

    def test_accepts_only_allowlisted_action(self):
        result = _parse_decision('{"action":"research_income","reason":"buscar","next_task":"revisar ofertas","success_check":"url y pago verificables"}')
        self.assertIn(result["action"], ACTIONS)

    def test_cycle_persists_decision_without_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cycle("objetivo de prueba", tmp,
                ask_fn=lambda prompt: '{"action":"improve_project","reason":"test","next_task":"añadir pruebas"}')
            self.assertFalse(result["executed"])
            state = json.loads((Path(tmp) / "autonomy_state.json").read_text())
            self.assertEqual(state["cycles"][0]["action"], "improve_project")
            self.assertTrue((Path(tmp) / "autonomy_log.jsonl").exists())

    def test_model_failure_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cycle(state_dir=tmp, ask_fn=lambda prompt: (_ for _ in ()).throw(RuntimeError("offline")))
            self.assertEqual(result["action"], "rest")
            self.assertFalse(result["executed"])


if __name__ == "__main__":
    unittest.main()
