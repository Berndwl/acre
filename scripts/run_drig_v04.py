"""Execute one loaded real-model tier or synthesize ACRE-DRIG v0.4 analyses."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.acre.discovery_lab.drig import selector_hash
from src.acre.discovery_lab.drig_v04 import RealModelClient, RealModelConfig, run_real_tier
from src.acre.discovery_lab.drig_v04_artifacts import cost_analysis, write_run
from src.acre.discovery_lab.drig_v04_routing import run_routing


RESULTS = ROOT / "results" / "drig_v04"


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    tier = sub.add_parser("tier")
    tier.add_argument("--tier", required=True, choices=("LOCAL_SMALL", "LOCAL_MEDIUM", "LOCAL_LARGE"))
    tier.add_argument("--model", required=True)
    tier.add_argument("--parameter-class", required=True)
    tier.add_argument("--quantization", required=True)
    tier.add_argument("--prompt", choices=("A", "B"), default="A")
    tier.add_argument("--seed", type=int, default=401)
    tier.add_argument("--temperature", type=float, default=0.0)
    tier.add_argument("--domains", nargs="+", default=None)
    tier.add_argument("--count", type=int, default=10)
    tier.add_argument("--track", default=None)
    analysis = sub.add_parser("cost-analysis")
    analysis.add_argument("--runs", nargs="+", required=True)
    routing = sub.add_parser("routing")
    routing.add_argument("--model", required=True)
    routing.add_argument("--small-run", required=True)
    routing.add_argument("--large-run", required=True)
    args = parser.parse_args()
    if args.command == "tier":
        config = RealModelConfig(tier=args.tier, model_id=args.model, parameter_class=args.parameter_class, quantization=args.quantization, temperature=args.temperature)
        result = run_real_tier(RealModelClient(config, args.prompt), seed=args.seed, domains=args.domains or ALL_DOMAINS, instance_count=args.count)
        track = args.track or {"LOCAL_SMALL": "small", "LOCAL_MEDIUM": "medium", "LOCAL_LARGE": "large"}[args.tier]
        print(write_run(RESULTS, track, result, [args.seed], {"primary_temperature": args.temperature}))
    elif args.command == "cost-analysis":
        loaded = []
        for path in args.runs:
            run = Path(path)
            metrics = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
            model = json.loads((run / "model_manifest.json").read_text(encoding="utf-8"))
            metrics["model_config"] = model
            loaded.append(metrics)
        result = cost_analysis(loaded)
        print(write_run(RESULTS, "cost_sensitivity", result, [401]))
    else:
        config = RealModelConfig(tier="LOCAL_SMALL", model_id=args.model, parameter_class="12B", quantization="Q4_K_M")
        result = run_routing(RealModelClient(config), Path(args.small_run), Path(args.large_run), seed=401)
        print(write_run(RESULTS, "routing", result, [401]))


if __name__ == "__main__":
    main()
