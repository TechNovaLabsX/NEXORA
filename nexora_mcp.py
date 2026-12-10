"""Optional local MCP bridge for explicitly supplied report JSON."""
from hashlib import sha256
from hmac import compare_digest
import json
import re

MAX_INPUT = 256 * 1024
OPERATIONS = {"inventory", "compare", "archive-diff", "archive-content-diff"}
COUNT_FIELDS = ("added", "removed", "metadata_changed", "content_changed")


def report_summary(report_json: str) -> dict:
    """Return a constrained summary. No paths, raw input data, or instructions are returned."""
    if len(report_json.encode("utf-8", errors="surrogatepass")) > MAX_INPUT:
        return {"status": "rejected", "reason": "Report exceeds 256 KiB."}
    try:
        report = json.loads(report_json)
    except (ValueError, RecursionError):
        return {"status": "rejected", "reason": "Invalid JSON."}
    if not isinstance(report, dict):
        return {"status": "rejected", "reason": "Expected a NEXORA report object."}
    op = report.get("operation")
    evidence = report.get("evidence")
    if report.get("schema_version") != 1 or not isinstance(op, str) or op not in OPERATIONS or not isinstance(evidence, dict):
        return {"status": "rejected", "reason": "Unsupported NEXORA report schema."}
    claimed = report.pop("report_sha256", None)
    fingerprint = "not_present"
    if claimed is not None:
        if not isinstance(claimed, str) or re.fullmatch("[a-f0-9]{64}", claimed) is None:
            return {"status": "rejected", "reason": "Invalid report fingerprint."}
        try:
            encoded = json.dumps(report, sort_keys=True, separators=(",", ":"),
                                 ensure_ascii=True, allow_nan=False)
        except (ValueError, RecursionError):
            return {"status": "rejected", "reason": "Unsupported data in report."}
        if not compare_digest(claimed, sha256(encoded.encode("ascii")).hexdigest()):
            return {"status": "rejected", "reason": "Report fingerprint mismatch."}
        fingerprint = "matches_supplied_report"
    counts = {field: len(evidence[field]) for field in COUNT_FIELDS
              if isinstance(evidence.get(field), list)}
    response = {"status": "ok", "operation": op, "counts": counts,
                "fingerprint": fingerprint,
                "limitation": "The bridge summarizes supplied data; it does not inspect the original artifact or authenticate the report."}
    if op == "compare" and isinstance(evidence.get("same_content"), bool):
        response["same_content_reported"] = evidence["same_content"]
    return response


if __name__ == "__main__":
    from mcp.server.fastmcp import FastMCP

    from mcp.types import ToolAnnotations

    server = FastMCP("NEXORA Evidence")
    server.tool(annotations=ToolAnnotations(
        title="Summarize a NEXORA report",
        readOnlyHint=True, destructiveHint=False,
        idempotentHint=True, openWorldHint=False,
    ))(report_summary)
    server.run(transport="stdio")
