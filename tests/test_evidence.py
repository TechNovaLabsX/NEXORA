import unittest

from nexora_workbench import evidence_record


class EvidenceTests(unittest.TestCase):
    def test_fingerprint_independent_of_key_order(self):
        a = evidence_record("inventory", {"name": "sample", "size_bytes": 7})
        b = evidence_record("inventory", {"size_bytes": 7, "name": "sample"})
        c = evidence_record("inventory", {"size_bytes": 8, "name": "sample"})
        self.assertEqual(a["report_sha256"], b["report_sha256"])
        self.assertNotEqual(a["report_sha256"], c["report_sha256"])
        self.assertEqual(len(a["report_sha256"]), 64)
        self.assertTrue(a["observations"])
        self.assertTrue(a["limitations"])
