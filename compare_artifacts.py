"""Compare the fingerprints and format metadata of two local artifacts."""
import argparse
import json
import sys

from nexora import inspect


def compare(before, after):
    fields = ("size_bytes", "sha256", "format")
    changes = {key: {"before": before[key], "after": after[key]}
               for key in fields if before[key] != after[key]}
    return {"schema_version": 1, "before": before, "after": after,
            "same_content": before["sha256"] == after["sha256"],
            "changes": changes}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args(argv)
    records = {}
    for name in ("before", "after"):
        try:
            records[name] = inspect(getattr(args, name))
        except (OSError, ValueError) as exc:
            reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            print(json.dumps({"schema_version": 1, "input": name, "error": reason}))
            return 1
    print(json.dumps(compare(records["before"], records["after"]), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
