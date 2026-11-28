"""A second demo must fail before it can consume the first demo's jobs."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

from sprint3_runtime.exercise import exclusive_exercise

ROOT = Path(__file__).resolve().parents[1]


class ExerciseIsolationTests(unittest.TestCase):
    def test_both_entry_points_reject_a_concurrent_exercise_and_release_the_lock(self):
        env = os.environ.copy()
        env.update(PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
        with exclusive_exercise():
            for script, args in (("run_sprint3_manual.py", ["--no-browser"]),
                                 ("run_sprint3_validation.py", ["--date", "2026-11-26"])):
                with self.subTest(entry=script):
                    completed = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / script), *args],
                                               cwd=ROOT, env=env, capture_output=True, text=True, timeout=10)
                    self.assertNotEqual(0, completed.returncode)
                    self.assertIn("Another Sprint 3 validation or walkthrough is running", completed.stderr)
        with exclusive_exercise():
            pass
