"""Evidence-first offline workbench; registered commands never run input files."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import sys
import json
from zipfile import ZipFile, BadZipFile

from nexora import MAX_BYTES, inspect
from compare_artifacts import compare

MAX_ENTRIES = 4096
MAX_NAMES = 256 * 1024
MAX_EXPANDED = 32 * 1024 * 1024


def list_members(path, verify_contents=False):
    path = Path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Only regular local files are accepted.")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
            raise ValueError("Archive must be a regular file of at most 64 MiB.")
        with ZipFile(stream) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ENTRIES:
                raise ValueError("Too many archive entries.")
            if verify_contents and sum(i.file_size for i in entries if not i.is_dir()) > MAX_EXPANDED:
                raise ValueError("Archive exceeds the 32 MiB content verification budget.")
            files = {}
            remaining = MAX_EXPANDED
            total_names = 0
            seen = set()
            for entry in entries:
                name = entry.orig_filename
                total_names += len(name.encode("utf-8"))
                if total_names > MAX_NAMES:
                    raise ValueError("Archive entry names exceed the report limit.")
                if name in seen:
                    raise ValueError("Duplicate archive names prevent reliable comparison.")
                seen.add(name)
                if not entry.is_dir():
                    files[name] = {"bytes": entry.file_size, "crc32": f"{entry.CRC:08x}"}
                    if verify_contents:
                        digest = hashlib.sha256()
                        count = 0
                        with archive.open(entry) as member:
                            while chunk := member.read(65536):
                                count += len(chunk)
                                remaining -= len(chunk)
                                if remaining < 0 or count > entry.file_size:
                                    raise ValueError("Archive member exceeds the verification budget.")
                                digest.update(chunk)
                        if count != entry.file_size:
                            raise ValueError("Archive member size does not match its metadata.")
                        files[name]["sha256"] = digest.hexdigest()
        after = os.fstat(stream.fileno())
        if fingerprint(before) != fingerprint(after):
            raise ValueError("Archive changed during inspection.")
        return files


def fingerprint(info):
    return info.st_size, info.st_mtime_ns, info.st_ctime_ns


def archive_diff(before, after):
    left, right = list_members(before), list_members(after)
    common = sorted(left.keys() & right.keys())
    return {"added": sorted(right.keys() - left.keys()),
            "removed": sorted(left.keys() - right.keys()),
            "metadata_changed": [{"member": name, "before": left[name], "after": right[name]}
                                 for name in common if left[name] != right[name]],
            "metadata_unchanged": sum(left[n] == right[n] for n in common),
            "basis": "ZIP central-directory names, uncompressed sizes and archive-declared CRC32",
            "limitations": ["Entry bodies were not verified or extracted.",
                            "Matching metadata is not proof of identical content.",
                            "APK signature, manifest permissions and runtime behavior were not checked."]}


def archive_content_diff(before, after):
    left = list_members(before, verify_contents=True)
    right = list_members(after, verify_contents=True)
    common = sorted(left.keys() & right.keys())
    changed = [name for name in common if left[name]["sha256"] != right[name]["sha256"]]
    return {"added": sorted(right.keys() - left.keys()),
            "removed": sorted(left.keys() - right.keys()),
            "content_changed": [{"member": name, "before": left[name], "after": right[name]}
                                for name in changed],
            "content_unchanged": len(common) - len(changed),
            "basis": "SHA-256 of streamed uncompressed file bytes; no extraction",
            "limitations": ["32 MiB expanded-data budget per archive.",
                            "Not a signature, permission or runtime behavior check."]}


METHODS = {
    "inventory": "Read file bytes and classify the prefix",
    "compare": "Compare size, format hints and full-file SHA-256",
    "archive-diff": "Compare archive-declared member metadata",
    "archive-content-diff": "Compare streamed archive member SHA-256",
}


def evidence_record(operation, evidence):
    method = METHODS[operation]
    if operation == "inventory":
        observations = ["Byte count and SHA-256 are computed from the selected file."]
        limitations = ["Format and architecture are header hints, not a file validation."]
    elif operation == "compare":
        observations = ["Comparison is based on file size, SHA-256 and format hints."]
        limitations = ["Matching hashes do not establish program behavior or origin."]
    elif operation == "archive-diff":
        observations = ["ZIP member names, declared sizes and declared CRC32 values."]
        limitations = evidence["limitations"]
    else:
        observations = ["SHA-256 was computed from streamed member bytes, not declared CRC32."]
        limitations = evidence["limitations"]
    report = {"schema_version": 1, "operation": operation, "method": method,
              "observations": observations, "limitations": limitations, "evidence": evidence}
    encoded = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    report["report_sha256"] = hashlib.sha256(encoded.encode("ascii")).hexdigest()
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="operation", required=True)
    for name, n in (("inventory", 1), ("compare", 2), ("archive-diff", 2), ("archive-content-diff", 2)):
        sub = cmds.add_parser(name)
        sub.add_argument("files", nargs=n, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.operation == "inventory":
            evidence = inspect(args.files[0])
        elif args.operation == "compare":
            evidence = compare(*(inspect(path) for path in args.files))
        elif args.operation == "archive-diff":
            evidence = archive_diff(*args.files)
        else:
            evidence = archive_content_diff(*args.files)
    except (BadZipFile, OSError, ValueError, RuntimeError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        print(json.dumps({"schema_version": 1, "operation": args.operation, "error": reason}))
        return 1
    print(json.dumps(evidence_record(args.operation, evidence), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
