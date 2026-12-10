from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

from compare_artifacts import compare
from nexora import inspect


class ComparisonTests(unittest.TestCase):
    def test_fingerprint_and_format(self):
        with tempfile.TemporaryDirectory() as root:
            left = Path(root) / "a"
            right = Path(root) / "b"
            left.write_bytes(b"%PDF-")
            right.write_bytes(b"%PDF-")
            self.assertTrue(compare(inspect(left), inspect(right))["same_content"])
            self.assertEqual(compare(inspect(left), inspect(right))["changes"], {})
            right.write_bytes(b"PK\x03\x04x")
            report = compare(inspect(left), inspect(right))
            self.assertFalse(report["same_content"])
            self.assertNotIn("size_bytes", report["changes"])
            self.assertEqual(report["changes"]["format"]["after"]["kind"], "ZIP")

    def test_cli_failure_identifies_input(self):
        script = Path(__file__).resolve().parents[1] / "compare_artifacts.py"
        with tempfile.TemporaryDirectory() as root:
            right = Path(root) / "missing"
            left = Path(root) / "existing"
            left.touch()
            result = subprocess.run([sys.executable, str(script), str(left), str(right)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout)["input"], "after")
