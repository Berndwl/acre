from __future__ import annotations

import argparse
import json

from .benchmark import CONDITIONS, freeze_manifest, run_canaries, run_matrix, summarize, validate_static


def main() -> None:
    p = argparse.ArgumentParser(); p.add_argument("--validate-integrity", action="store_true"); p.add_argument("--canary", action="store_true")
    p.add_argument("--split", choices=["calibration", "test", "holdout"]); p.add_argument("--all-conditions", action="store_true")
    p.add_argument("--model", default="gemma-native"); p.add_argument("--freeze", action="store_true"); p.add_argument("--summarize", action="store_true")
    args = p.parse_args(); out = {}
    if args.validate_integrity: out["integrity"] = validate_static()
    if args.canary: out["canary"] = run_canaries(args.model)
    if args.freeze: out["freeze"] = freeze_manifest({"provider": "LM_STUDIO", "model": args.model, "temperature": 0, "structured_output": "prompted_json"})
    if args.split: out[args.split] = run_matrix(args.split, args.model, CONDITIONS)
    if args.summarize: out["summary"] = summarize()
    print(json.dumps(out, indent=2))


if __name__ == "__main__": main()
