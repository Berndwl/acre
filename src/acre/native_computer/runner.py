"""Command-line entry point for local, repository-controlled execution."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from .benchmark import RESULT_ROOT, run_fixture_smoke, write_scaffold
from .lmstudio import LMStudioNativeProvider
from .matrix import run_full_matrix, validate_matrix
from .operationalization import CONDITIONS


def _record_model_evidence(kind: str, result: dict) -> None:
    summary_path = RESULT_ROOT / "summary" / "latest.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else write_scaffold()
    summary.setdefault("real_model_evidence", {})[kind] = {
        "valid": result.get("valid"), "strict_json": result.get("strict_json"),
        "model": result.get("model"), "provider": result.get("provider"),
        "latency_ms": result.get("latency_ms"), "prompt_tokens": result.get("prompt_tokens"),
        "output_tokens": result.get("output_tokens"), "error": result.get("error"),
    }
    if kind == "visual_probe" and result.get("valid"):
        summary["readiness"]["visual_provider"] = "AVAILABLE_REAL_LOCAL_MODEL"
        summary["verdicts"]["visual_computer_use"] = "SUPPORTED_IN_SINGLE_REAL_GEMMA_PROBE_FULL_MATRIX_PENDING"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="ACRE native computer-use v0.1 runner")
    parser.add_argument("--prepare", action="store_true", help="Write frozen dataset/readiness artifacts without desktop interaction")
    parser.add_argument("--fixture-smoke", action="store_true", help="Run real controlled Win32 fixture interactions")
    parser.add_argument("--model-probe", action="store_true", help="Run one real LM Studio Gemma argument-binding probe")
    parser.add_argument("--visual-probe", type=Path, help="Run one real LM Studio visual observation on a local screenshot")
    parser.add_argument("--model", default="google/gemma-4-12b")
    parser.add_argument("--validate-matrix", action="store_true", help="Validate and freeze all execution mappings without running empirical tasks")
    parser.add_argument("--full-matrix", action="store_true", help="Execute the frozen interactive matrix after the readiness gate passes")
    parser.add_argument("--split", choices=("calibration", "test", "holdout", "all"), default="all")
    parser.add_argument("--condition", choices=CONDITIONS)
    parser.add_argument("--all-conditions", action="store_true")
    args = parser.parse_args()
    output = {}
    if args.prepare or not (args.fixture_smoke or args.model_probe or args.visual_probe or args.validate_matrix or args.full_matrix):
        output["prepare"] = write_scaffold()
    if args.validate_matrix:
        output["matrix_validation"] = validate_matrix(write_artifacts=True)
    if args.full_matrix:
        if args.all_conditions == bool(args.condition):
            parser.error("--full-matrix requires exactly one of --condition or --all-conditions")
        selected = list(CONDITIONS) if args.all_conditions else [args.condition]
        model = LMStudioNativeProvider(args.model) if any(name in {"MODEL_ONLY", "MODEL_ONLY_REPAIRED", "ACRE_HYBRID"} for name in selected) else None
        output["full_matrix"] = run_full_matrix(args.split, selected, model=model)
    if args.fixture_smoke:
        write_scaffold()
        output["fixture_smoke"] = run_fixture_smoke()
    if args.model_probe:
        provider = LMStudioNativeProvider(args.model)
        output["model_probe"] = provider.bind_arguments(
            "Enter Keizersgracht 1, Amsterdam, postcode 1015CJ",
            {"street": {"type": "string"}, "city": {"type": "string"}, "postcode": {"type": "string"}},
        )
        path = RESULT_ROOT / "models" / "gemma_argument_probe.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(output["model_probe"], indent=2, sort_keys=True), encoding="utf-8")
        _record_model_evidence("argument_probe", output["model_probe"])
    if args.visual_probe:
        provider = LMStudioNativeProvider(args.model)
        output["visual_probe"] = provider.visual_observe(str(args.visual_probe.resolve()))
        path = RESULT_ROOT / "models" / "gemma_visual_probe.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(output["visual_probe"], indent=2, sort_keys=True), encoding="utf-8")
        _record_model_evidence("visual_probe", output["visual_probe"])
    if args.model_probe or args.visual_probe:
        try:
            metadata = json.loads(subprocess.run(["lms", "ps", "--json"], capture_output=True, text=True, check=True).stdout)
            path = RESULT_ROOT / "models" / "provider_metadata.json"
            path.write_text(json.dumps(metadata, indent=2, sort_keys=True), encoding="utf-8")
        except Exception as exc:
            output["provider_metadata_error"] = f"{type(exc).__name__}: {exc}"
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
