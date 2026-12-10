from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from nexora_workbench import archive_content_diff


class VerifiedArchiveTests(unittest.TestCase):
    def test_same_uncompressed_content_across_encodings(self):
        with tempfile.TemporaryDirectory() as root:
            a, b = Path(root) / "a.apk", Path(root) / "b.apk"
            with ZipFile(a, "w", ZIP_STORED) as z:
                z.writestr("same", b"same")
                z.writestr("different", b"a")
            with ZipFile(b, "w", ZIP_DEFLATED) as z:
                z.writestr("same", b"same")
                z.writestr("different", b"b")
            result = archive_content_diff(a, b)
            self.assertEqual(result["content_unchanged"], 1)
            self.assertEqual(result["content_changed"][0]["member"], "different")
            self.assertNotEqual(result["content_changed"][0]["before"]["sha256"],
                                result["content_changed"][0]["after"]["sha256"])
            self.assertEqual(set(Path(root).iterdir()), {a, b})
            with patch("nexora_workbench.MAX_EXPANDED", 3):
                with self.assertRaises(ValueError):
                    archive_content_diff(a, b)
