"""NEXORA: read-only inventory of explicitly selected local files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

MAX_BYTES = 64 * 1024 * 1024
HEADER_BYTES = 4096


def identify(head):
    if head.startswith(b"\x7fELF") and len(head) >= 20:
        width = {1: 32, 2: 64}.get(head[4])
        endian = {1: "little", 2: "big"}.get(head[5])
        if width and endian:
            machine = int.from_bytes(head[18:20], endian)
            cpu = {3: "x86", 62: "x86-64", 40: "ARM", 183: "AArch64", 243: "RISC-V"}
            return {"kind": "ELF", "bits": width, "endianness": endian,
                    "architecture": cpu.get(machine, "unknown")}
    if head.startswith(b"MZ") and len(head) >= 64:
        offset = int.from_bytes(head[60:64], "little")
        if 64 <= offset <= len(head) - 6 and head[offset:offset+4] == b"PE\0\0":
            machine = int.from_bytes(head[offset+4:offset+6], "little")
            cpu = {0x14c: "x86", 0x8664: "x86-64", 0xaa64: "AArch64"}
            return {"kind": "PE", "architecture": cpu.get(machine, "unknown")}
        return {"kind": "MZ (PE signature unconfirmed)"}
    if head[:4] in {b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",
                    b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe"}:
        return {"kind": "Mach-O (signature)"}
    for prefix, kind in ((b"PK\x03\x04", "ZIP"), (b"PK\x05\x06", "ZIP"),
                         (b"%PDF-", "PDF"), (b"\x89PNG\r\n\x1a\n", "PNG")):
        if head.startswith(prefix):
            return {"kind": kind}
    return {"kind": "unknown"}


def inspect(path):
    path = Path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Only regular files are accepted; symbolic links are excluded.")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
            raise ValueError("Not a regular file or exceeds the 64 MiB limit.")
        head = stream.read(HEADER_BYTES)
        digest = hashlib.sha256(head)
        size = len(head)
        while True:
            chunk = stream.read(64 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError("File exceeds the 64 MiB limit.")
            digest.update(chunk)
        after = os.fstat(stream.fileno())
        if size != before.st_size or (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("File changed during inspection. Retry with a stable copy.")
    return {"name": path.name, "size_bytes": size, "sha256": digest.hexdigest(),
            "format": identify(head)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    rows = []
    failed = False
    for path in args.files:
        try:
            rows.append(inspect(path))
        except (OSError, ValueError) as exc:
            rows.append({"name": path.name, "error": str(exc) if isinstance(exc, ValueError)
                         else type(exc).__name__})
            failed = True
    print(json.dumps({"schema_version": 1, "artifacts": rows}, indent=2, ensure_ascii=True))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
