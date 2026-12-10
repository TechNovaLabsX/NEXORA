import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import warnings
from zipfile import ZipFile, ZIP_DEFLATED

from apk_permissions import ANDROID, NO_STRING, manifest_permissions, read_apk


def pack(fmt, *items):
    return struct.pack("<" + fmt, *items)


def chunk(kind, header, tail):
    return pack("HHI", kind, 8 + len(header), 8 + len(header) + len(tail)) + header + tail


def fixture(permissions, utf8=True):
    strings = ["manifest", "uses-permission", ANDROID, "name", *permissions]
    data = bytearray()
    offsets = []
    for s in strings:
        offsets.append(len(data))
        if utf8:
            b = s.encode("utf-8")
            data.extend(pack("BB", len(s), len(b)) + b + b"\0")
        else:
            b = s.encode("utf-16-le")
            data.extend(pack("H", len(b)//2) + b + b"\0\0")
    data.extend(b"\0" * (-len(data) % 4))
    table = pack("I" * len(offsets), *offsets)
    pool = chunk(1, pack("IIIII", len(strings), 0, 0x100 if utf8 else 0, 28 + len(table), 0),
                 table + data)
    node_header = pack("II", 1, NO_STRING)

    def start(index, attr=b""):
        tail = pack("IIHHHHHH", NO_STRING, index, 20, 20, int(bool(attr)), 0, 0, 0)
        return chunk(0x0102, node_header, tail + attr)

    def stop(index):
        return chunk(0x0103, node_header, pack("II", NO_STRING, index))

    rows = b"".join(start(1, pack("IIIHBBI", 2, 3, NO_STRING, 8, 0, 3, i)) + stop(1)
                    for i in range(4, len(strings)))
    return chunk(3, b"", pool + start(0) + rows + stop(0))


class ApkPermissionTests(unittest.TestCase):
    def test_both_string_encodings(self):
        perm = "android.permission.INTERNET"
        for utf8 in (True, False):
            self.assertEqual(manifest_permissions(fixture([perm], utf8)), {perm})

    def test_malformed_tree(self):
        raw = fixture([])
        for bad in (raw[:-1], b"\x03\0\x08\0\0\0\0\0", b"plain XML"):
            with self.assertRaises(ValueError):
                manifest_permissions(bad)

    def test_local_cli(self):
        with tempfile.TemporaryDirectory() as root:
            a, b = Path(root) / "a.apk", Path(root) / "b.apk"
            for path, names in ((a, ["com.example.OLD"]), (b, ["com.example.NEW"])):
                with ZipFile(path, "w", ZIP_DEFLATED) as archive:
                    archive.writestr("AndroidManifest.xml", fixture(names))
            script = Path(__file__).resolve().parents[1] / "apk_permissions.py"
            res = subprocess.run([sys.executable, str(script), str(a), str(b)],
                                 capture_output=True, text=True, check=True)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["added"], ["com.example.NEW"])
            self.assertEqual(payload["removed"], ["com.example.OLD"])
            self.assertEqual(sorted(p.name for p in Path(root).iterdir()), ["a.apk", "b.apk"])

    def test_duplicate_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            sample = Path(root) / "duplicate.apk"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with ZipFile(sample, "w") as archive:
                    archive.writestr("AndroidManifest.xml", fixture([]))
                    archive.writestr("AndroidManifest.xml", fixture([]))
            with self.assertRaises(ValueError):
                read_apk(sample)
