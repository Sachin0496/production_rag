"""End-to-end tests for the optional Ragas CLI."""

import json
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

SCRIPT = Path(__file__).with_name("score_retrieval.py")


class RetrievalEvalTests(unittest.TestCase):
    def run_cli(self, data: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            cases = Path(tmp) / "cases.jsonl"
            cases.write_text(data, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(SCRIPT), str(cases)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=60,
            )

    def test_missing_optional_dependency_explains_setup(self):
        result = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), str(SCRIPT.with_name("example.jsonl"))],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("evals/requirements.txt", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    @unittest.skipUnless(find_spec("ragas"), "Install evals/requirements.txt to score cases")
    def test_scores_unique_files_and_github_sources_including_empty_results(self):
        issue = "https://github.com/example/repo/issues/3"
        cases = [
            {
                "question": "Where did this behavior change?",
                "expected_sources": ["a.py", issue, "missing.py"],
                "sources": [
                    {"file_path": "a.py", "start_line": 1},
                    {"file_path": "a.py", "start_line": 20},
                    {"file_path": None, "url": issue},
                    {"file_path": "extra.py"},
                    {"file_path": "other.py"},
                ],
            },
            {
                "question": "Where is the setup guide?",
                "expected_sources": ["README.md"],
                "sources": [],
            },
        ]
        result = self.run_cli("\n".join(json.dumps(row) for row in cases))
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        first, empty = report["cases"]
        self.assertEqual(first["precision"], 0.5)
        self.assertAlmostEqual(first["recall"], 2 / 3)
        self.assertEqual(first["missing"], ["missing.py"])
        self.assertEqual(first["unexpected"], ["extra.py", "other.py"])
        self.assertEqual((empty["precision"], empty["recall"]), (0.0, 0.0))
        self.assertEqual(report["mean_precision"], 0.25)
        self.assertAlmostEqual(report["mean_recall"], 1 / 3)

    def test_invalid_cases_report_the_line_without_a_partial_score(self):
        valid = '{"question":"Q","expected_sources":["a.py"],"sources":[]}'
        for bad_row in (
            "{",
            '{"question":"Q","expected_sources":[],"sources":[]}',
            '{"question":"Q","expected_sources":["a.py"],"sources":[{"snippet":"x"}]}',
            '{"question":"Q","expected_sources":["a.py"]}',
            '{"question":"","expected_sources":["a.py"],"sources":[]}',
        ):
            with self.subTest(bad_row=bad_row):
                result = self.run_cli(valid + "\n" + bad_row)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("line 2", result.stderr)
                self.assertFalse(result.stdout)

    def test_empty_dataset_is_rejected(self):
        result = self.run_cli("  \n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no cases", result.stderr)
