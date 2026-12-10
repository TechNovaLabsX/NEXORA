import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import nexora


class InventoryTests(unittest.TestCase):
    def test_elf_header(self):
        elf = bytearray(64)
        elf[:6] = b"\x7fELF\x02\x01"
        elf[18] = 62
        self.assertEqual(nexora.identify(elf), {
            "kind": "ELF", "bits": 64, "endianness": "little", "architecture": "x86-64"
        })

    def test_pe_architecture(self):
        pe = bytearray(128)
        pe[:2] = b"MZ"
        pe[60] = 64
        pe[64:70] = b"PE\0\0\x64\x86"
        self.assertEqual(nexora.identify(pe)["architecture"], "x86-64")

    def test_truncation(self):
        self.assertEqual(nexora.identify(b"\x7fELF"), {"kind": "unknown"})
        self.assertEqual(nexora.identify(b"MZ"), {"kind": "unknown"})

    def test_file(self):
        with tempfile.TemporaryDirectory() as root:
            sample = Path(root) / "mock.pdf"
            payload = b"%PDF-1.7\n" + b"X" * 80_000
            sample.write_bytes(payload)
            result = nexora.inspect(sample)
            self.assertEqual(result["sha256"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(result["size_bytes"], len(payload))
            self.assertEqual(result["format"], {"kind": "PDF"})
            self.assertEqual(sample.read_bytes(), payload)

    def test_directory_disallowed(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                nexora.inspect(root)

    def test_symbolic_link_disallowed(self):
        with tempfile.TemporaryDirectory() as root:
            sample = Path(root) / "sample"
            sample.touch()
            link = Path(root) / "link"
            try:
                link.symlink_to(sample)
            except (NotImplementedError, OSError):
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                nexora.inspect(link)

    def test_cli_mixed_inputs(self):
        with tempfile.TemporaryDirectory() as root:
            sample = Path(root) / "empty.bin"
            sample.touch()
            missing = Path(root) / "not-present"
            proc = subprocess.run(
                [sys.executable, str(Path(nexora.__file__)), str(sample), str(missing)],
                capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 1)
            report = json.loads(proc.stdout)
            self.assertEqual(report["schema_version"], 1)
            self.assertEqual(report["artifacts"][0]["sha256"], hashlib.sha256(b"").hexdigest())
            self.assertEqual(report["artifacts"][1]["error"], "FileNotFoundError")
