"""Exercise the offline viewer in real Chromium, using only synthetic reports."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


URL = (Path(__file__).resolve().parents[1] / "viewer" / "index.html").as_uri()
HTML_NAME = "<img src=x onerror=alert(1)>"
PERMISSION_REPORT = {
    "schema_version": 1,
    "operation": "manifest-permissions-diff",
    "added": ["com.example.NEW", HTML_NAME],
    "removed": ["com.example.OLD"],
    "unchanged_count": 3,
    "limitations": ["Not proof that an Android permission was granted."],
}


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height in ((390, 844), (1280, 800)):
            page = browser.new_page(viewport={"width": width, "height": height})
            external = []
            errors = []
            dialogs = []
            page.on("request", lambda r: external.append(r.url) if r.url.startswith(("https:", "http:")) else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
            page.goto(URL, wait_until="load")
            page.get_by_role("button", name="Try sample").click()
            page.get_by_text("assets/tutorial.json", exact=True).wait_for()
            assert page.locator("#out").is_visible()
            dimension = page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert dimension, f"Horizontal overflow at {width}px"
            file_control = page.locator("#file")
            file_control.set_input_files({"name": "permissions.json", "mimeType": "application/json",
                                          "buffer": json.dumps(PERMISSION_REPORT).encode()})
            page.get_by_text("com.example.NEW", exact=True).wait_for()
            assert page.get_by_text("com.example.OLD", exact=True).is_visible()
            assert page.get_by_text(HTML_NAME, exact=True).is_visible()
            assert page.locator("#changes img").count() == 0
            assert page.get_by_text(PERMISSION_REPORT["limitations"][0], exact=True).is_visible()
            file_control.set_input_files({"name": "invalid.json", "mimeType": "application/json",
                                          "buffer": b"not JSON"})
            page.get_by_text("This file is not valid JSON.", exact=True).wait_for()
            assert not page.locator("#out").is_visible()
            page.get_by_role("button", name="Clear").click()
            assert page.get_by_text("Report cleared.", exact=True).is_visible()
            assert not external and not dialogs and not errors, (external, dialogs, errors)
            page.close()
            print(f"PASS at {width}px: local sample, permission diff, safe text, invalid JSON, clear, no HTTP")
        browser.close()


if __name__ == "__main__":
    run()
