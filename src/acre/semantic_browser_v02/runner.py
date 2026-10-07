from __future__ import annotations

import argparse
import json

from .benchmark import CONDITIONS, freeze_manifest, run_difficulty_canary, run_integrity_canaries, run_matrix, run_repair_ablation, summarize, validate_static


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--validate-integrity", action="store_true"); p.add_argument("--integrity-canaries", action="store_true")
    p.add_argument("--difficulty-canary", action="store_true"); p.add_argument("--freeze", action="store_true")
    p.add_argument("--split", choices=["calibration", "test", "holdout"], default="calibration")
    p.add_argument("--run-matrix", action="store_true"); p.add_argument("--repair-ablation", action="store_true")
    p.add_argument("--demo", action="store_true"); p.add_argument("--summarize", action="store_true")
    p.add_argument("--model", default="gemma-native"); p.add_argument("--headed", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--watch", action="store_true"); p.add_argument("--action-delay-ms", type=int, default=500)
    args = p.parse_args(); out = {}
    if args.validate_integrity: out["integrity"] = validate_static()
    if args.integrity_canaries: out["integrity_canaries"] = run_integrity_canaries(args.model, args.headed)
    if args.difficulty_canary: out["difficulty_canary"] = run_difficulty_canary(args.model, args.headed)
    if args.freeze: out["freeze"] = freeze_manifest({"provider": "LM_STUDIO", "model": args.model, "temperature": 0, "structured_output": "prompted_json"})
    if args.demo: out["demo"] = run_matrix("calibration", args.model, True, True, args.action_delay_ms, CONDITIONS, True)
    if args.run_matrix: out[args.split] = run_matrix(args.split, args.model, args.headed, args.watch, args.action_delay_ms)
    if args.repair_ablation: out["repair_ablation"] = run_repair_ablation(args.model, args.headed)
    if args.summarize: out["summary"] = summarize()
    print(json.dumps(out, indent=2))


if __name__ == "__main__": main()
