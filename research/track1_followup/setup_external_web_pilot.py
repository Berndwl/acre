"""Capture independent web pages for the H5 spatial pilot.

This creates input records for human annotation. It does not invent labels and
does not score a page until annotations are present.
"""
from __future__ import annotations

import argparse
import json
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def capture(urls: list[str], out_path: Path, width: int, height: int) -> dict[str, Any]:
    placeholder_hosts = {"example.org", "example.net", "example.com"}
    placeholders = [url for url in urls if urlparse(url).hostname in placeholder_hosts]
    if placeholders:
        result = {
            "status": "BLOCKED_DATA",
            "reason": "Placeholder example domains are documentation pages, not independent benchmark sites.",
            "placeholder_urls": placeholders,
        }
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    local_urls = [url for url in urls if urlparse(url).hostname in {"127.0.0.1", "localhost"}]
    for url in local_urls:
        parsed = urlparse(url)
        try:
            with socket.create_connection((parsed.hostname, parsed.port or 80), timeout=2):
                pass
        except OSError as exc:
            result = {
                "status": "BLOCKED_SERVER",
                "reason": f"Local web server is not reachable from this process: {exc}",
                "url": url,
            }
            out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
            return result
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        result = {"status": "BLOCKED_DATA", "reason": f"Playwright unavailable: {exc}"}
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    records = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, timeout=10_000)
            for index, url in enumerate(urls):
                page = browser.new_page(viewport={"width": width, "height": height})
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=10_000)
                except Exception as exc:
                    records.append({
                        "site_id": f"external_site_{index:03d}",
                        "url": url,
                        "status": "CAPTURE_FAILED",
                        "reason": f"{type(exc).__name__}: {exc}",
                        "annotations": [],
                        "annotation_status": "REQUIRED",
                    })
                    page.close()
                    continue
                nodes = page.locator("body *").evaluate_all(
                    """els => els.map((e, i) => {
                      const r = e.getBoundingClientRect();
                      const style = getComputedStyle(e);
                      const text = (e.innerText || e.textContent || '').trim().replace(/\\s+/g, ' ');
                      return {node_id: `site${i}_n${i}`, tag: e.tagName.toLowerCase(),
                        text: text.slice(0, 500), xpath: `//*[@data-acre-node='site${i}_n${i}']`,
                        bounding_box: {x:r.x,y:r.y,width:r.width,height:r.height},
                        is_visible: !!(r.width && r.height && style.visibility !== 'hidden' && style.display !== 'none')};
                    })"""
                )
                # Make node identifiers resolvable in the captured HTML snapshot.
                page.evaluate("""nodes => nodes.forEach((n, i) => {
                    const e = document.querySelectorAll('body *')[i];
                    if (e) e.setAttribute('data-acre-node', n.node_id);
                })""", nodes)
                snapshot = out_path.parent / f"{out_path.stem}_{index}.html"
                snapshot.write_text(page.content(), encoding="utf-8")
                records.append({
                    "site_id": f"external_site_{index:03d}",
                    "domain": page.url.split('/')[2] if '//' in page.url else page.url,
                    "url": page.url,
                    "captured_at": datetime.now(timezone.utc).isoformat(),
                    "viewport": {"width": width, "height": height},
                    "html_snapshot": str(snapshot),
                    "dom_nodes": nodes,
                    "annotations": [],
                    "annotation_status": "REQUIRED",
                })
                page.close()
            browser.close()
    except Exception as exc:
        result = {"status": "BLOCKED_DATA", "reason": f"Capture failed: {type(exc).__name__}: {exc}"}
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    captured_count = sum(1 for record in records if "dom_nodes" in record)
    payload = {"status": "ANNOTATION_REQUIRED", "site_count": len(records), "captured_site_count": captured_count, "records": records}
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", action="append", required=True, help="Independent site URL; repeat for each site")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--height", type=int, default=1200)
    args = parser.parse_args()
    result = capture(args.url, args.out, args.width, args.height)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
