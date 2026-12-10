# NEXORA offline release notes

## What works

- Identify common local file formats and selected binary architectures. Export file size and SHA-256 as JSON.
- Compare two artifacts, or compare APK/ZIP entries by archive-declared metadata or streamed SHA-256.
- Compare permission names declared in compiled Android manifests. This does not determine granted permissions, verify signatures, or inspect app behavior.
- Open a local report in `viewer/index.html` without uploading it. The viewer displays findings and their limitations.
- An optional local MCP server summarizes an explicitly provided report without browsing the local filesystem, executing programs or returning filenames.

## Verified checks

- [Chromium at 390 px and 1280 px](https://github.com/TechNovaLabsX/NEXORA/actions/runs/48573969135): synthetic sample, permission-report display, safe literal text, invalid JSON handling, clear, no HTTP requests.
- [Offline inventory tests](https://github.com/TechNovaLabsX/NEXORA/actions/workflows/tests.yml): synthetic format metadata, fingerprints, archive comparisons, and compiled manifest fixtures.
- [Optional MCP integration](https://github.com/TechNovaLabsX/NEXORA/actions/workflows/mcp.yml): a standard MCP client initializes a local stdio connection, discovers the report summary tool and calls it with synthetic evidence.

## Getting started

See the [Workbench guide](WORKBENCH.md) and [MCP setup](MCP.md). These results cover the offline workflows, not all binaries, all Android apps, or direct connection inside every AI app. Claude Code and Gemini CLI have setup instructions; neither branded client was the client used in the integration test. ChatGPT web needs an authorized private tunnel and a reachable NEXORA host, or an authenticated remote endpoint. No such connection is included in this release.
