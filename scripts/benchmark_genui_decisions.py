"""Sequential, offline, real-model development comparison. No synthetic timings.

Run each backend in a fresh process to isolate optional dependencies and model memory.
The hand-labelled fixture is for development, never advertised as a held-out benchmark.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["retrieval", "gemma_choice", "mediapipe", "gliner", "gliner_decide"], required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    fixture = ROOT / "data/genui/decision_dev.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    from acre.reference_app.edge.backends import BACKENDS, CRITERIA
    from acre.reference_app.edge.engine import EdgeEngine
    engine = EdgeEngine()
    import torch
    hardware = {"platform": platform.platform(), "python": platform.python_version(), "cpu": platform.processor(), "cuda": torch.cuda.is_available(), "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None, "gpu_bytes": torch.cuda.get_device_properties(0).total_memory if torch.cuda.is_available() else None}
    records = []
    for case in data["cases"]:
        started = time.perf_counter()
        if args.backend == "retrieval":
            rankings, stats = engine.retrieve([case["text"]], "hybrid")
            if stats["fallback"]:
                raise RuntimeError(f"Real Gemma unavailable: {stats['fallback']}")
            best, second = rankings[0][:2]
            accepted = best["lexical"] > 0 or ((best["semantic"] or 0) >= .60 and (best["semantic"] or 0) - (second["semantic"] or 0) >= .04)
            result = {"selected": best["component"], "accepted": accepted, "confidence_kind": "ranking_score", "score": best["score"]}
        else:
            result = BACKENDS.choose(args.backend, case["text"], engine.provider)
        elapsed = (time.perf_counter() - started) * 1000
        predicted = result["selected"] if result["accepted"] else "none"
        records.append({**case, **result, "effective": predicted, "correct": predicted == case["expected"], "wall_ms": round(elapsed, 3)})
        print(f"{case['id']}: {predicted} expected={case['expected']} {elapsed:.1f}ms", flush=True)
    timings = sorted(record["wall_ms"] for record in records[1:])
    ui = [record for record in records if record["expected"] != "none"]
    ood = [record for record in records if record["expected"] == "none"]
    accepted = [record for record in records if record["effective"] != "none"]
    summary = {"raw_top1_correct": sum(r["selected"] == r["expected"] for r in records), "correct": sum(r["correct"] for r in records), "total": len(records), "ui_correct": sum(r["correct"] for r in ui), "ui_total": len(ui), "ood_correct": sum(r["correct"] for r in ood), "ood_total": len(ood), "accepted_correct": sum(r["correct"] for r in accepted), "accepted_total": len(accepted), "first_call_ms": records[0]["wall_ms"], "subsequent_p50_ms": statistics.median(timings), "subsequent_p95_ms": timings[min(len(timings)-1, int(.95*len(timings)))]}
    extraction = []
    if args.backend == "gliner":
        for case in data["extraction_cases"]:
            started = time.perf_counter()
            entities = BACKENDS.extract(case["text"])
            extraction.append({**case, "actual": entities, "wall_ms": round((time.perf_counter()-started)*1000, 3)})
    versions = {}
    for name in ["torch", "transformers", "sentence-transformers"]:
        versions[name] = importlib.metadata.version(name)
    if args.backend == "mediapipe":
        import mediapipe
        versions["mediapipe"] = mediapipe.__version__
    if args.backend in {"gliner", "gliner_decide"}:
        versions["gliner2"] = importlib.metadata.version("gliner2")
    config = json.loads((ROOT / "configs/genui_edge_experiments.json").read_text())
    result = {"created_at": datetime.now(timezone.utc).isoformat(), "backend": args.backend, "execution_device": "CPU XNNPACK" if args.backend == "mediapipe" else "CUDA" if hardware["cuda"] else "CPU", "model_source": config["models"].get(args.backend,config["native_gemma"]), "fixture_sha256": hashlib.sha256(fixture.read_bytes()).hexdigest(), "purpose": data["purpose"], "method": "single sequential pass, batch=1, first call includes lazy initialization; subsequent unique prompts include no exact prompt repeats; retrieval has 8 candidates and abstention, decision routes have 8+none; provisional acceptance thresholds unchanged", "hardware": hardware, "versions": versions, "criteria": CRITERIA, "summary": summary, "records": records, "extraction": extraction}
    output = args.output or ROOT / f"results/genui_decisions_2026_10_20/{args.backend}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
