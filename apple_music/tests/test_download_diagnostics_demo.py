import json
from pathlib import Path
import subprocess
import sys
import unittest


DEMO = Path(__file__).resolve().parents[2] / "examples" / "download_diagnostics.py"
STAGES = ["Telegram connection", "Source lookup", "Media download", "Telegram delivery"]


class DownloadDiagnosticsDemoTests(unittest.TestCase):
    def run_demo(self, *args):
        return subprocess.run(
            [sys.executable, str(DEMO), *args], capture_output=True, text=True, timeout=5
        )

    def test_batch_json_uses_all_cases_and_keeps_failures_in_the_correct_stage(self):
        completed = self.run_demo("--all", "--json")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        reports = json.loads(completed.stdout)
        expected = {
            "connection-failed": ["unreachable", "not reached", "not reached", "not reached"],
            "lookup-timeout": ["completed", "timed out", "not reached", "not reached"],
            "download-failed": ["completed", "completed", "failed", "not reached"],
            "delivery-unconfirmed": ["completed", "completed", "completed", "receipt missing"],
            "delivered": ["completed", "completed", "completed", "receipt recorded"],
        }
        self.assertEqual([report["scenario"] for report in reports], list(expected))
        for report in reports:
            with self.subTest(case=report["scenario"]):
                self.assertIs(report["synthetic"], True)
                self.assertEqual([row["stage"] for row in report["findings"]], STAGES)
                self.assertEqual([row["status"] for row in report["findings"]], expected[report["scenario"]])

    def test_default_report_stays_one_object_and_preserves_delivery_guidance(self):
        completed = self.run_demo("--json")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report["scenario"], "delivery-unconfirmed")
        self.assertIn("/uploads before retrying", report["next_step"])

    def test_selecting_one_case_returns_one_json_report(self):
        completed = self.run_demo("--case", "lookup-timeout", "--json")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report["scenario"], "lookup-timeout")
        self.assertEqual(report["findings"][1]["status"], "timed out")

    def test_repeated_case_runs_only_selected_cases_in_order(self):
        completed = self.run_demo("--case", "delivered", "--case", "lookup-timeout", "--json")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        reports = json.loads(completed.stdout)
        self.assertEqual([report["scenario"] for report in reports], ["delivered", "lookup-timeout"])

    def test_scenario_names_can_be_listed_as_json(self):
        completed = self.run_demo("--list-cases", "--json")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        names = json.loads(completed.stdout)
        self.assertEqual(len(names), 5)
        self.assertIn("delivery-unconfirmed", names)
        self.assertTrue(all(isinstance(name, str) for name in names))

    def test_batch_text_keeps_each_report_separate(self):
        completed = self.run_demo("--all")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        reports = completed.stdout.strip().split("\n\n")
        self.assertEqual(len(reports), 5)
        self.assertIn("Telegram delivery: receipt missing", reports[3])
        self.assertIn("Telegram delivery: receipt recorded", reports[4])

    def test_batch_and_single_case_flags_are_mutually_exclusive(self):
        completed = self.run_demo("--all", "--case", "lookup-timeout")
        self.assertEqual(completed.returncode, 2, completed.stderr)


if __name__ == "__main__":
    unittest.main()
