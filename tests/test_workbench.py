from pathlib import Path
import tempfile
import unittest
import warnings
from zipfile import ZipFile, BadZipFile

from nexora_workbench import archive_diff, list_members


def write_zip(path, rows):
    with ZipFile(path, "w") as archive:
        for name, contents in rows:
            archive.writestr(name, contents)


class WorkbenchTests(unittest.TestCase):
    def test_compare_archives_without_extracting(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            old, new = root / "old.apk", root / "new.apk"
            write_zip(old, [("before", b"old"), ("change", b"first"), ("equal", b"same")])
            write_zip(new, [("../outside", b"new"), ("change", b"other"), ("equal", b"same")])
            report = archive_diff(old, new)
            self.assertEqual(report["added"], ["../outside"])
            self.assertEqual(report["removed"], ["before"])
            self.assertEqual(report["metadata_changed"][0]["member"], "change")
            self.assertEqual(report["metadata_unchanged"], 1)
            self.assertEqual(sorted(x.name for x in root.iterdir()), ["new.apk", "old.apk"])

    def test_duplicate_names_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            archive = Path(root) / "dup.zip"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                write_zip(archive, [("same", b"a"), ("same", b"b")])
            with self.assertRaises(ValueError):
                list_members(archive)

    def test_invalid_zip_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            sample = Path(root) / "invalid.apk"
            sample.write_bytes(b"not an archive")
            with self.assertRaises(BadZipFile):
                list_members(sample)
