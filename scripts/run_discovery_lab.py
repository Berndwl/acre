"""Run ACRE-DP experiments and preserve the complete per-run artifact contract."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from src.acre.discovery_lab.artifacts import write_run
from src.acre.discovery_lab.lab import DISCOVERY_LAB


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--playground", choices=["all", "unsupervised", "perception", "cs2", "active-perception", "rl-teacher", "world-model", "transfer"], default="all")
    parser.add_argument("--seeds", nargs="+", type=int, default=[1, 7, 21, 42, 84])
    parser.add_argument("--demo")
    parser.add_argument("--results-root", default="results/discovery_lab")
    args = parser.parse_args()
    names = [x["slug"] for x in DISCOVERY_LAB.catalog()] + ["transfer"] if args.playground == "all" else [args.playground]
    report = {}
    for name in names:
        result = DISCOVERY_LAB.evaluate(name, args.seeds, demo_path=args.demo)
        run = write_run(args.results_root, name, result, {"playground": name, "seeds": args.seeds, "demo": args.demo})
        report[name] = {"status": result.get("status"), "verdict": result.get("hypothesis_verdict"), "artifact": str(run)}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
