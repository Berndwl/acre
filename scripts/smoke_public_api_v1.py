"""Run reproducible HTTP-only smoke checks against a running ACRE Public API."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen


def call(base: str, method: str, path: str, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    request = Request(base + path, data=body, method=method, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=300) as response:
        return json.loads(response.read())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8899")
    parser.add_argument("--wikipedia", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    common = {
        "goal": "Mark order 1842 as shipped.",
        "capabilities": ["orders.get", "orders.mark_shipped"],
        "context": {"capability_arguments": {"orders.get": {"order_id": 1842}, "orders.mark_shipped": {"order_id": 1842}}},
    }
    repair = call(base, "POST", "/v1/runs", {**common, "execution_mode": "MANAGED", "semantic_policy": "NO_MODEL", "context": {**common["context"], "scenario": "FALSE_SUCCESS"}})
    managed = call(base, "POST", "/v1/runs", {**common, "execution_mode": "MANAGED", "semantic_policy": "NO_MODEL"})
    byo = call(base, "POST", "/v1/runs", {**common, "execution_mode": "BYO_EXECUTOR", "semantic_policy": "NO_MODEL"})
    while byo["status"] == "WAITING_FOR_EXECUTOR":
        action = byo["pending_action"]
        state = {"order.status": "SHIPPED" if action["purpose"] == "VERIFY" else "PROCESSING"}
        byo = call(base, "POST", f"/v1/actions/{action['action_id']}/result", {"executor_result": {"status": "SUCCESS"}, "observed_state": state})
    result = {
        "health": call(base, "GET", "/health"),
        "openapi_operation_count": sum(len([m for m in item if m in {"get", "post", "put", "delete", "patch"}]) for item in call(base, "GET", "/openapi.json")["paths"].values()),
        "managed": {"run_id": managed["run_id"], "status": managed["status"], "usage": managed["usage"]},
        "repair": {"run_id": repair["run_id"], "status": repair["status"], "usage": repair["usage"]},
        "byo": {"run_id": byo["run_id"], "status": byo["status"], "usage": byo["usage"]},
    }
    for name, run in (("managed", managed), ("repair", repair), ("byo", byo)):
        result[name]["trace_events"] = len(call(base, "GET", f"/v1/runs/{run['run_id']}/trace?view=full")["events"])
    if args.wikipedia:
        wiki = call(base, "POST", "/v1/runs", {
            "goal": "Which of Mercury, Venus, Earth and Mars has the longest sidereal rotation period?",
            "execution_mode": "MANAGED", "semantic_policy": "AUTO",
            "context": {"start_url": "https://en.wikipedia.org/wiki/Solar_System", "model": "gemma-native"},
            "policy": {"max_steps": 20},
            "capabilities": ["browser.read_page", "browser.click", "browser.navigate"],
        })
        run_id = wiki["run_id"]
        result["wikipedia"] = {"run_id": run_id, "status": wiki["status"], "result": wiki["result"], "usage": wiki["usage"],
            "trace_events": len(call(base, "GET", f"/v1/runs/{run_id}/trace?view=full")["events"]),
            "state": call(base, "GET", f"/v1/runs/{run_id}/state"),
            "evidence": call(base, "GET", f"/v1/runs/{run_id}/evidence"),
            "frontier": call(base, "GET", f"/v1/runs/{run_id}/frontier")}
    text = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
