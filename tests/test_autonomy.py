import json
import tempfile
import unittest
from pathlib import Path

from hugo.autonomy import ACTIONS, _parse_decision, run_cycle, run_loop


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

    def test_loop_runs_requested_number_and_sleeps_between_cycles(self):
        seen = []
        sleeps = []
        def cycle(goal, state_dir):
            seen.append((goal, state_dir))
            return {"action": "rest"}
        count = run_loop("goal", "state-test", 60, 3, cycle_fn=cycle,
                         sleep_fn=sleeps.append)
        self.assertEqual(count, 3)
        self.assertEqual(len(seen), 3)
        self.assertEqual(sleeps, [60, 60])

    def test_loop_stops_after_three_model_failures(self):
        count = run_loop("goal", "state-test", 60, 0,
                         cycle_fn=lambda goal, state_dir: {"model_error": "offline"},
                         sleep_fn=lambda seconds: None)
        self.assertEqual(count, 3)

    def test_loop_rejects_unsafe_fast_interval(self):
        with self.assertRaises(ValueError):
            run_loop(interval_seconds=10)


if __name__ == "__main__":
    unittest.main()
