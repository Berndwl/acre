"""Compact evidence dashboard for native computer use."""

from __future__ import annotations

import html
import json
from pathlib import Path


RESULT = Path(__file__).resolve().parents[3] / "results" / "native_computer_use_v01" / "summary" / "latest.json"


def render_native_computer_lab(page: str = "overview") -> str:
    data = json.loads(RESULT.read_text(encoding="utf-8")) if RESULT.exists() else {"status": "NOT_PREPARED"}
    dataset = data.get("dataset", {})
    cards = [
        ("Execution", data.get("status", "NOT_PREPARED")),
        ("Frozen tasks", str(dataset.get("tasks", 0))),
        ("Applications", str(len(dataset.get("applications", [])))),
        ("Failure cases", str(dataset.get("failure_cases", 0))),
        ("Structured", data.get("readiness", {}).get("structured_provider", "UNKNOWN")),
        ("Visual", data.get("readiness", {}).get("visual_provider", "UNKNOWN")),
    ]
    card_html = "".join(f"<article><small>{html.escape(label)}</small><strong>{html.escape(value)}</strong></article>" for label, value in cards)
    pages = ["overview", "tasks", "perception", "actions", "verification", "repair", "models", "failures", "results"]
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>ACRE Native Computer Use</title>
<style>body{{font:15px system-ui;background:#0b1119;color:#edf4ff;margin:0}}main{{max-width:1120px;margin:auto;padding:32px}}nav a{{color:#87d8ff;margin-right:14px}}section{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:24px 0}}article,pre{{background:#151f2d;border:1px solid #2b3e55;border-radius:10px;padding:18px}}strong{{display:block;font-size:23px;margin-top:8px}}pre{{white-space:pre-wrap}}</style></head><body><main>
<h1>ACRE Native Computer Use</h1><p>Observe → decide → act → independently verify → repair or stop.</p>
<nav>{''.join(f"<a href='/computer-use-lab/native/{item}'>{item}</a>" for item in pages)}</nav>
<h2>{html.escape(page)}</h2><section>{card_html}</section><pre>{html.escape(json.dumps(data.get('verdicts', data), indent=2, sort_keys=True))}</pre>
</main></body></html>"""
