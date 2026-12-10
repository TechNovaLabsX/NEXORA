import json
import unittest

from nexora_mcp import report_summary
from nexora_workbench import evidence_record


class ReportSummaryTests(unittest.TestCase):
    def test_valid_report_without_leaking_input_strings(self):
        report = evidence_record("inventory", {"name": "secret-file", "size_bytes": 7})
        result = report_summary(json.dumps(report))
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["fingerprint"], "matches_supplied_report")
        self.assertNotIn("secret-file", json.dumps(result))

    def test_rejects_tampered_and_unrecognized_reports(self):
        report = evidence_record("inventory", {"name": "example", "size_bytes": 7})
        report["evidence"]["size_bytes"] = 8
        self.assertEqual(report_summary(json.dumps(report))["status"], "rejected")
        self.assertEqual(report_summary('{"schema_version":1,"operation":[],"evidence":{}}')["status"], "rejected")
        self.assertEqual(report_summary("[]")["status"], "rejected")

    def test_bounds_and_displays_count(self):
        result = report_summary('{"schema_version":1,"operation":"archive-diff","evidence":{"added":["a","b"]}}')
        self.assertEqual(result["counts"], {"added": 2})
        self.assertEqual(report_summary(" " * (257 * 1024))["status"], "rejected")
