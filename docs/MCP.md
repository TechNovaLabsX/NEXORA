# NEXORA Evidence MCP (optional)

This local stdio server exposes one operation: summarize NEXORA JSON that the user explicitly supplies. It does not expose filesystem paths, shell commands, program execution, network requests or capability chaining. It returns counts and a report fingerprint check, not file names, extracted strings, or untrusted instructions. A matching report hash checks consistency only; it is not a signature.

The core CLI and offline viewer do not require an MCP SDK. For the optional bridge, use Python 3.11+ and install the official Python SDK (1.x) in a dedicated virtual environment:

    python3 -m venv .venv
    .venv/bin/python -m pip install 'mcp>=1,<2'

Example configuration for Claude Code on macOS/Linux (use the full paths for your clone):

    claude mcp add --transport stdio nexora -- /absolute/path/NEXORA/.venv/bin/python /absolute/path/NEXORA/nexora_mcp.py

For other MCP clients, register a local stdio server with the virtual environment's Python executable as the command and the absolute script path as its sole argument. On Windows, the venv interpreter path is normally .venv\Scripts\python.exe. Client support for launching local stdio processes varies. No remote server is provided. Installation or a live handshake in Claude, Cursor or another client is not implied by this file.

Only provide your report to an MCP client if you are comfortable with that client's handling of the input text. Clients that send prompts to hosted models can transmit the original supplied text, even though NEXORA's bridge returns only a constrained summary. Use the local viewer if the report must remain on your device.

Official references: [Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk) and [Claude Code MCP configuration](https://code.claude.com/docs/en/mcp).

## Gemini CLI

```sh
gemini mcp add nexora /absolute/path/NEXORA/.venv/bin/python /absolute/path/NEXORA/nexora_mcp.py
gemini mcp list
```

This is the local stdio setup for Gemini CLI, not a claim that the Gemini web or mobile app can launch a local process. See the [Gemini CLI MCP guide](https://geminicli.com/docs/tools/mcp-server/).

## ChatGPT web and other cloud clients

The local stdio server cannot be connected directly from the ChatGPT web or mobile app. A cloud client needs a supported remote HTTPS MCP endpoint and a client account that allows a custom connector. NEXORA does not currently publish that endpoint. A future hosted connection should require authentication and use only deliberately shared, sanitized summaries. Use the [offline viewer](../viewer/index.html) when reports must stay on your device. See the [official ChatGPT MCP connection guide](https://developers.openai.com/api/docs/guides/custom-mcp-server).
