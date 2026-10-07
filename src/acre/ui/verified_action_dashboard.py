"""Compact developer dashboard for verified-action experiments."""

from __future__ import annotations

import html
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3] / "results" / "verified_action_runtime_v01" / "summary" / "full_results.json"


def render_verified_action_lab(page: str = "overview") -> str:
    data = json.loads(ROOT.read_text(encoding="utf-8")) if ROOT.exists() else {"status": "NOT_RUN"}
    metrics = data.get("metrics", {})
    full = metrics.get("FULL_VERIFIED_RUNTIME", {})
    trust = metrics.get("B0_TRUST_EXECUTOR", {})
    cards = [
        ("Verified success", f"{100 * full.get('task_success', 0):.1f}%"),
        ("False success", f"{100 * full.get('false_success_rate', 0):.1f}%"),
        ("Trust-executor false success", f"{100 * trust.get('false_success_rate', 0):.1f}%"),
        ("Prevented precondition failures", str(full.get("precondition_failures_prevented", 0))),
        ("Verification observations", str(full.get("verification_observations", 0))),
        ("Verification model calls", str(full.get("verification_model_calls", 0))),
    ]
    card_html = "".join(f"<article><small>{html.escape(label)}</small><strong>{html.escape(value)}</strong></article>" for label, value in cards)
    payload = html.escape(json.dumps(data.get("verdicts", data), indent=2, sort_keys=True))
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>ACRE Verified Action Lab</title>
<style>body{{font:15px system-ui;background:#0c1017;color:#e9eef7;margin:0}}main{{max-width:1100px;margin:auto;padding:32px}}nav a{{color:#8dd5ff;margin-right:16px}}section{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:24px 0}}article,pre{{background:#151d29;border:1px solid #29384c;border-radius:10px;padding:18px}}strong{{display:block;font-size:28px;margin-top:8px}}pre{{white-space:pre-wrap}}</style></head><body><main><h1>ACRE Verified Action Lab</h1><p>ACTION_DISPATCHED ≠ VERIFIED_SUCCESS</p>
<nav>{''.join(f"<a href='/verified-action-lab/{item}'>{item}</a>" for item in ['overview','preconditions','postconditions','partial-success','idempotency','repair','domains','results'])}</nav>
<h2>{html.escape(page)}</h2><section>{card_html}</section><pre>{payload}</pre></main></body></html>"""

