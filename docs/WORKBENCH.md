# NEXORA Workbench: architecture and tradeoffs

This comparison covers representative source files and published contracts, not a whole-repository audit or comparative benchmark.

- [REA CLI launcher](https://github.com/morluto/rea/blob/HEAD/scripts/rea.mjs) checks the Node runtime and routes requests to its CLI/MCP runtime. Its [result contracts](https://github.com/morluto/rea/blob/HEAD/docs/reference/mcp-contracts.md) preserve the original evidence behind summaries and comparison results. Native providers can increase depth but add setup and compatibility dependencies.
- [Craft Anything's workspace](https://github.com/storytold/craft-anything/blob/HEAD/Cargo.toml) separates formats, analysis, evidence and the UI. Its [evidence module](https://github.com/storytold/craft-anything/blob/HEAD/crates/evidence/src/lib.rs) differentiates observed, derived and inferred findings. The desktop and agent workflow has more moving parts than a local file review needs.
- NEXORA's first workbench prioritizes a small, original, dependency-free local CLI. It never installs, executes or extracts its input. A shared JSON envelope gives each operation a consistent destination for its evidence. This reduces setup for the supported checks; it does not claim comparable depth, performance or format coverage.

## Try it

```sh
python3 nexora_workbench.py inventory example.bin
python3 nexora_workbench.py compare old.bin new.bin
python3 nexora_workbench.py archive-diff old.apk new.apk
python3 -m unittest discover -s tests -v
```

The archive command supports ZIP container metadata, including APKs. It reports member names added/removed and differences in declared size or CRC32. It does not verify entry bodies, package permissions, signatures or runtime behavior. Matching metadata does not prove matching contents. Duplicate entries are rejected rather than silently overwritten; path-like entries are reported as text and are never extracted.

Use `python3 nexora_workbench.py archive-content-diff old.apk new.apk` to additionally compare SHA-256 fingerprints of actual uncompressed member bytes. This streams entries in memory without writing them to disk or running them. It supports up to 32 MiB of expanded contents per archive and fails on unreadable, encrypted or invalid input rather than guessing. Compression-only changes do not count as member-content changes. This is not APK signature or permission verification.

## Offline report viewer

Download `viewer/index.html` and open it in a browser as a local file. Use **Try sample** to see the layout. For a real comparison, save a report with the command below, then select its JSON file in the viewer:

```sh
python3 nexora_workbench.py archive-content-diff old.apk new.apk > report.json
```

There is no server or file upload. The viewer accepts a NEXORA JSON report (up to 2 MiB), not an APK. Each list shows the first 50 entries; the full report remains on your device. A report hash, if present, is displayed as recorded, not independently verified by the viewer. The sample is illustrative, not a real app analysis.

## Scope for the framework

The supported workflow is **Inspect → Compare → Review** for files you own or are allowed to examine. Release comparisons distinguish declared metadata from locally measured hashes. A source-free rebuild agent, binary execution, remote target probing, exploit development, and authentication or license bypass are outside this project's current scope. Success on the implemented offline checks does not imply feature parity with either reference project.

## Declared permission changes

```sh
python3 apk_permissions.py old.apk new.apk
```

This separate CLI compares declared Android permission names in the root compiled binary `AndroidManifest.xml`. It handles UTF-8 and UTF-16 string pools, rejects malformed or duplicate manifests, and reads at most 1 MiB from the manifest. It does not install or run either app, verify signatures, determine granted permissions, compare SDK conditions, or inspect app components. Save the output as JSON to open it in the offline viewer; the optional MCP bridge does not accept this separate report format.

See the [AOSP binary resource format definitions](https://android.googlesource.com/platform/frameworks/base/+/368cd19d031f5a0b219ea92531d11ccb0ee66c4d/libs/androidfw/include/androidfw/ResourceTypes.h) for the published format reference. Tests use synthetic APK containers and do not certify compatibility with all real APKs.
