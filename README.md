# NEXORA

An offline, read-only tool for cataloguing local artifacts before defensive reverse engineering. It never executes a file, connects to the network, or extracts archives. It reports only a format hint, size, basename and SHA-256 fingerprint.

## Run

Python 3.10 or newer; no external packages.

```sh
python3 nexora.py path/to/sample.bin path/to/another-file
python3 -m unittest discover -s tests -v
```

Example for an empty local file named `empty.bin`:

```json
{
  "schema_version": 1,
  "artifacts": [{
    "name": "empty.bin",
    "size_bytes": 0,
    "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "format": {"kind": "unknown"}
  }]
}
```

ELF and PE headers can reveal basic architecture metadata; Mach-O, ZIP, PDF and PNG are signature hints. Unknown files still get a fingerprint. This is not a verdict about a file’s safety, a disassembler, or a full format validator. The file limit is 64 MiB; PE headers beyond the first 4 KiB are not examined. Multiple files produce one JSON report; failures are listed per file and produce exit status 1.

## Compare two versions

```sh
python3 compare_artifacts.py before.bin after.bin
```

The JSON reports whether content fingerprints match and shows old/new values for any changes to byte size, fingerprint, or identified format. It does not execute or extract either input. A report with differences is a successful comparison; an unreadable input is an error.

## Workbench and optional MCP

- [Workbench guide](docs/WORKBENCH.md): run inventory, file diffs and two APK/ZIP comparison modes, including bounded member-content comparison.
- [Offline HTML viewer](viewer/index.html): download the file and open it locally to review a NEXORA JSON report, with no upload.
- [MCP setup](docs/MCP.md): optionally expose one constrained report-summary command to local stdio clients, including the documented Claude Code setup. No binary execution, filesystem browsing, or network access is exposed.
