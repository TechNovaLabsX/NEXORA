"""Read-only comparison of declared permissions in local APK manifests."""
import argparse
import json
import os
from pathlib import Path
import stat
import struct
import sys
from zipfile import BadZipFile, ZipFile

from nexora import MAX_BYTES
from nexora_workbench import fingerprint

MAX_MANIFEST = 1024 * 1024
ANDROID = "http://schemas.android.com/apk/res/android"
NO_STRING = 0xffffffff


def values(buf, offset, fmt):
    if offset < 0 or offset + struct.calcsize("<" + fmt) > len(buf):
        raise ValueError("Truncated binary XML.")
    return struct.unpack_from("<" + fmt, buf, offset)


def string_reader(buf, header):
    if header < 28:
        raise ValueError("Invalid string pool header.")
    count, styles, flags, base, style_base = values(buf, 8, "IIIII")
    end = style_base or len(buf)
    if count > 12_000 or header + 4 * (count + styles) > base or not base <= end <= len(buf):
        raise ValueError("Invalid or out-of-budget string pool.")
    pool = buf[:end]
    cache = {}

    def length(offset, is_utf8):
        unit = "B" if is_utf8 else "H"
        width = 1 if is_utf8 else 2
        mask = 0x80 if is_utf8 else 0x8000
        a, = values(pool, offset, unit)
        offset += width
        if a & mask:
            b, = values(pool, offset, unit)
            a = ((a & (mask - 1)) << (width * 8)) | b
            offset += width
        return a, offset

    def read(index):
        if index == NO_STRING:
            return None
        if not 0 <= index < count:
            raise ValueError("Invalid string reference.")
        if index not in cache:
            relative, = values(buf, header + 4 * index, "I")
            pos = base + relative
            utf8 = bool(flags & 0x100)
            n, pos = length(pos, utf8)
            if utf8:
                n, pos = length(pos, True)
            else:
                n *= 2
            term = 1 if utf8 else 2
            if n > 16384 or pos + n + term > end or any(pool[pos+n:pos+n+term]):
                raise ValueError("Invalid or overlong XML string.")
            cache[index] = bytes(pool[pos:pos+n]).decode("utf-8" if utf8 else "utf-16-le")
        return cache[index]

    return read


def manifest_permissions(data):
    """Read direct uses-permission declarations from compiled Android binary XML."""
    if len(data) > MAX_MANIFEST:
        raise ValueError("Manifest exceeds 1 MiB.")
    root, pos, size = values(data, 0, "HHI")
    if root != 3 or not 8 <= pos <= size or size != len(data):
        raise ValueError("Expected a compiled Android binary XML manifest.")
    text = None
    elements = []
    permissions = set()
    seen_root = False
    view = memoryview(data)
    while pos < size:
        kind, header, width = values(view, pos, "HHI")
        if not 8 <= header <= width <= size - pos:
            raise ValueError("Invalid binary XML chunk length.")
        chunk = view[pos:pos+width]
        pos += width
        if kind == 1:
            if text is not None:
                raise ValueError("Unexpected second string pool.")
            text = string_reader(chunk, header)
        elif kind in (0x0102, 0x0103):
            if text is None or header < 16:
                raise ValueError("Element before string pool or invalid node header.")
            ns_i, name_i = values(chunk, header, "II")
            name = (text(ns_i), text(name_i))
            if kind == 0x0103:
                if not elements or elements.pop() != name:
                    raise ValueError("Unbalanced manifest elements.")
                continue
            off, stride, count = values(chunk, header+8, "HHH")
            if width < header+20 or off < 20 or stride < 20 or header+off+stride*count > width:
                raise ValueError("Invalid manifest attributes.")
            if not elements:
                if seen_root or name != (None, "manifest"):
                    raise ValueError("Expected one manifest root.")
                seen_root = True
            if len(elements) > 64:
                raise ValueError("Manifest nesting exceeds limit.")
            if elements == [(None, "manifest")] and name in {
                (None, "uses-permission"), (None, "uses-permission-sdk-23"),
                (None, "uses-permission-sdk-m")
            }:
                for i in range(count):
                    a = header + off + i*stride
                    ns, key, raw = values(chunk, a, "III")
                    value_size, _, data_type, value = values(chunk, a+12, "HBBI")
                    if text(ns) == ANDROID and text(key) == "name":
                        entry = text(raw) if raw != NO_STRING else (
                            text(value) if value_size == 8 and data_type == 3 else None)
                        if not entry or len(entry) > 512:
                            raise ValueError("Unresolved or invalid permission name.")
                        permissions.add(entry)
                        if len(permissions) > 512:
                            raise ValueError("Too many declared permissions.")
            elements.append(name)
        elif kind not in (0x0180, 0x0100, 0x0101, 0x0104):
            raise ValueError("Unsupported binary XML chunk.")
    if elements or not seen_root:
        raise ValueError("Manifest tree is incomplete.")
    return permissions


def read_apk(path):
    path = Path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("APK must be a regular local file.")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
            raise ValueError("APK must be a regular file of at most 64 MiB.")
        with ZipFile(stream) as apk:
            manifests = [i for i in apk.infolist() if i.orig_filename == "AndroidManifest.xml"]
            if len(manifests) != 1 or manifests[0].file_size > MAX_MANIFEST:
                raise ValueError("Expected exactly one AndroidManifest.xml of at most 1 MiB.")
            with apk.open(manifests[0]) as member:
                data = member.read(MAX_MANIFEST + 1)
        if fingerprint(before) != fingerprint(os.fstat(stream.fileno())):
            raise ValueError("APK changed while reading.")
    return manifest_permissions(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args(argv)
    try:
        before, after = read_apk(args.before), read_apk(args.after)
    except (BadZipFile, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc) if isinstance(exc, ValueError) else type(exc).__name__}))
        return 1
    result = {"schema_version": 1, "operation": "manifest-permissions-diff",
              "added": sorted(after - before), "removed": sorted(before - after),
              "unchanged_count": len(before & after),
              "basis": "Declared permission names in compiled AndroidManifest.xml",
              "limitations": ["No signature or package trust verification.",
                              "Not proof a permission was granted or used.",
                              "SDK conditions and permission attribute changes are not compared."]}
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
