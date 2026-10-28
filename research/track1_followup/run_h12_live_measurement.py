"""Measure H12 against a live llama-server without inferred runtime numbers."""
from __future__ import annotations

import argparse
import json
import math
import time
import urllib.error
import urllib.request
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research.track1_v2.h12_logits_v2.dataset import load_benchmark_dataset, permute_scenario_candidates
from research.track1_v2.h12_logits_v2.adapters import ZeroDecodeLogitsAdapterV2


def post(url: str, payload: dict) -> tuple[dict, float]:
    req = urllib.request.Request(url.rstrip('/') + "/completion", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=60) as response:
        value = json.loads(response.read().decode())
    return value, (time.perf_counter() - start) * 1000.0


def selected_key(response: dict, keys: list[str]) -> str | None:
    positions = response.get("completion_probabilities", [])
    if not positions or "top_logprobs" not in positions[0]:
        return None
    scores = {key: -25.0 for key in keys}
    for key in keys:
        values = [item.get("logprob", -25.0) for item in positions[0]["top_logprobs"] if item.get("token", "").strip() == key]
        if values:
            scores[key] = math.log(sum(math.exp(v) for v in values))
    return max(scores, key=scores.get)


def run(endpoint: str, limit: int) -> dict:
    splits = load_benchmark_dataset()
    test = splits.get("test", [])
    scenarios = test[:limit]
    requested_limit = limit
    adapter = ZeroDecodeLogitsAdapterV2(base_url=endpoint)
    measurements = []
    permutation_matches = []
    for scenario in scenarios:
        prompt = adapter.format_prompt(scenario)
        payload = {"prompt": prompt, "n_predict": 1, "n_probs": 100, "temperature": 0.0}
        try:
            response, elapsed = post(endpoint, payload)
        except Exception as exc:
            return {"status": "BLOCKED_SERVER", "endpoint": endpoint, "reason": f"{type(exc).__name__}: {exc}"}
        keys = [option.key for option in scenario.options]
        key = selected_key(response, keys)
        timings = response.get("timings", {})
        selected_id = next((option.id for option in scenario.options if option.key == key), None)
        measurements.append({
            "scenario_id": scenario.id,
            "selected_key": key,
            "selected_id": selected_id,
            "gold_key": scenario.gold_key,
            "correct": key == scenario.gold_key,
            "elapsed_ms": elapsed,
            "predicted_tokens": timings.get("predicted_n"),
            "prompt_tokens": timings.get("prompt_n"),
        })
        permuted = permute_scenario_candidates(scenario, seed=9000 + len(measurements))
        perm_response, _ = post(endpoint, {"prompt": adapter.format_prompt(permuted), "n_predict": 1, "n_probs": 100, "temperature": 0.0})
        perm_key = selected_key(perm_response, [o.key for o in permuted.options])
        perm_id = next((option.id for option in permuted.options if option.key == perm_key), None)
        permutation_matches.append(selected_id == perm_id)
    elapsed_values = sorted(item["elapsed_ms"] for item in measurements)
    p95 = elapsed_values[min(len(elapsed_values) - 1, max(0, math.ceil(0.95 * len(elapsed_values)) - 1))]
    return {
        "status": "COMPLETE",
        "endpoint": endpoint,
        "requested_limit": requested_limit,
        "available_test_scenarios": len(test),
        "n_test": len(measurements),
        "limit_satisfied": len(measurements) >= requested_limit,
        "accuracy": sum(item["correct"] for item in measurements) / len(measurements) if measurements else None,
        "elapsed_ms_p95": p95 if measurements else None,
        "permutation_consistency": sum(permutation_matches) / len(permutation_matches) if permutation_matches else None,
        "measurements": measurements,
        "note": "HTTP llama-server request time and server-reported token counts; this is not a zero-decode measurement. If requested_limit exceeds available_test_scenarios, n_test is capped by the benchmark and is not an N=requested_limit result.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="http://127.0.0.1:1237")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.endpoint, args.limit)
    # Never overwrite a completed measurement with a transient server outage.
    if result.get("status") == "BLOCKED_SERVER" and args.out.exists():
        existing = json.loads(args.out.read_text(encoding="utf-8"))
        if existing.get("status") == "COMPLETE":
            result["preserved_existing_complete_result"] = str(args.out)
        else:
            args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
