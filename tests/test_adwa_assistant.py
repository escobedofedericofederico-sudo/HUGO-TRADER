import tempfile
import unittest
from pathlib import Path

from adwa_assistant import build_task_plan, save_plan


class AdwaAssistantTests(unittest.TestCase):
    def test_selfie_requires_real_human_capture(self):
        plan = build_task_plan("Record short selfie videos in English")
        self.assertEqual(plan["task_type"], "selfie_video")
        self.assertTrue(plan["human_capture_required"])
        self.assertFalse(plan["synthetic_submission_allowed"])
        self.assertEqual(plan["payment"], "NOT_EARNED_UNTIL_APPROVED")

    def test_photo_task_does_not_allow_synthetic_evidence(self):
        plan = build_task_plan("Take photos of objects in your home")
        self.assertEqual(plan["task_type"], "photo_capture")
        self.assertFalse(plan["synthetic_submission_allowed"])
        self.assertIn("Solo referencias", plan["image_generation"])

    def test_plan_is_saved(self):
        plan = build_task_plan("Read sentences aloud in Spanish")
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "plan.json"
            save_plan(plan, target)
            self.assertTrue(target.exists())
            self.assertIn("voice_recording", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
