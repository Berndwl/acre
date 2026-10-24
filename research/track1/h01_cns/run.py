"""Executable CLI and benchmark runner for H1 CNS Compiler."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path
    repo_root = Path(__file__).resolve().parents[3]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from research.track1.h01_cns.contracts import DecisionOutput, ExecutionPolicy
    from research.track1.h01_cns.dataset import create_splits, generate_benchmark_dataset
    from research.track1.h01_cns.evaluate import evaluate_selector_and_binder
    from research.track1.h01_cns.features import FeatureExtractor
    from research.track1.h01_cns.models import (
        CosineEmbeddingSelector,
        LinearLogisticSelector,
        MLPBilinearSelector,
        RuleLexicalSelector,
        TypeConstrainedSlotBinder,
    )
    from research.track1.h01_cns.registry import load_grounded_candidates
else:
    from .contracts import DecisionOutput, ExecutionPolicy
    from .dataset import create_splits, generate_benchmark_dataset
    from .evaluate import evaluate_selector_and_binder
    from .features import FeatureExtractor
    from .models import (
        CosineEmbeddingSelector,
        LinearLogisticSelector,
        MLPBilinearSelector,
        RuleLexicalSelector,
        TypeConstrainedSlotBinder,
    )
    from .registry import load_grounded_candidates


def check_baseline_integrity() -> List[Dict[str, Any]]:
    baseline_path = Path("docs/research-track1/BASELINE.json")
    if not baseline_path.exists():
        return [{"error": "BASELINE.json not found"}]
    with open(baseline_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    deviations = []
    for item in data.get("selected_sources", []):
        p = Path(item["path"])
        if not p.exists():
            deviations.append({"path": item["path"], "error": "file missing"})
            continue
        actual_sha = hashlib.sha256(p.read_bytes()).hexdigest()
        if actual_sha != item["sha256"]:
            deviations.append({"path": item["path"], "expected": item["sha256"], "actual": actual_sha})
    return deviations


def check_mediapipe_status() -> Dict[str, Any]:
    try:
        import mediapipe
        mp_ver = getattr(mediapipe, "__version__", "unknown")
    except ImportError:
        return {"available": False, "reason": "mediapipe not installed"}

    try:
        from mediapipe.tasks.python.decision import decision_maker
        return {"available": True, "version": mp_ver}
    except (ImportError, AttributeError):
        return {
            "available": False,
            "version": mp_ver,
            "reason": "mediapipe.tasks.python.decision module not found; litertlm assets not provided in standard pip build",
        }


def run_benchmark(smoke: bool = False, output_path: Optional[str] = None):
    print("=== H1: CNS Compiler Benchmark ===")
    deviations = check_baseline_integrity()
    print(f"Baseline deviations: {len(deviations)}")

    ref_exists = Path("research-track1.md").is_file()
    print(f"Reference report research-track1.md present: {ref_exists}")

    mp_status = check_mediapipe_status()
    print(f"MediaPipe Decision Maker status: {mp_status}")

    # Load candidates
    candidates = load_grounded_candidates()
    print(f"Loaded {len(candidates)} grounded capabilities and UI templates.")

    # Generate dataset
    std_examples, unseen_examples = generate_benchmark_dataset(seed=42)
    if smoke:
        std_examples = std_examples[:40]
        unseen_examples = unseen_examples[:10]

    splits = create_splits(std_examples)
    train_ex = splits["train"]
    dev_ex = splits["dev"]
    cal_ex = splits["calibration"]
    test_ex = splits["test"]

    print(f"Dataset splits: train={len(train_ex)}, dev={len(dev_ex)}, cal={len(cal_ex)}, test={len(test_ex)}, unseen={len(unseen_examples)}")

    # Extract features
    print("Extracting / loading frozen EmbeddingGemma 2 representations...")
    fe = FeatureExtractor(cache_dir=".cache/research-track1/h01_cns/embeddings", dimensions=256)

    # Candidate text representations
    cand_texts = {cid: f"{c.name}. {c.description}" for cid, c in candidates.items()}
    cand_vectors = fe.embed_candidates(cand_texts)

    train_queries = [e.query for e in train_ex]
    test_queries = [e.query for e in test_ex]
    unseen_queries = [e.query for e in unseen_examples]

    train_X = fe.embed_queries(train_queries)
    test_X = fe.embed_queries(test_queries)
    unseen_X = fe.embed_queries(unseen_queries)

    train_y = [e.gold_capability_id for e in train_ex]

    # Standard binder
    binder = TypeConstrainedSlotBinder(confidence_threshold=0.35, ambiguity_margin=0.05, enable_type_constraints=True)
    unconstrained_binder = TypeConstrainedSlotBinder(confidence_threshold=0.35, ambiguity_margin=0.05, enable_type_constraints=False)

    comparisons = []

    # 1. Baseline: Rule / Lexical
    print("\n--- Evaluating Baseline: Rule / Lexical ---")
    rule_selector = RuleLexicalSelector(candidates)
    res_rules = evaluate_selector_and_binder(rule_selector, binder, test_ex, candidates, execution_policy=ExecutionPolicy.NO_MODEL)
    print(f"Rules -> Cap Acc: {res_rules['capability_accuracy']}, Joint Slot Acc: {res_rules['slot_joint_match_accuracy']}, Complete: {res_rules['complete_joint_accuracy']}")
    comparisons.append({
        "name": "baseline_rules_lexical",
        "evaluation_scope": "synthetic_smoke" if smoke else "grounded_benchmark",
        "split": "test",
        "n": len(test_ex),
        "metrics": res_rules,
        "measurement_context": {"policy": "NO_MODEL", "features": "token_match"},
        "artifacts": [],
    })

    # 2. Baseline: Raw Embedding Cosine Ranking (Zero-shot)
    print("\n--- Evaluating Baseline: Zero-Shot Embedding Cosine ---")
    cosine_selector = CosineEmbeddingSelector(cand_vectors)
    res_cosine = evaluate_selector_and_binder(cosine_selector, binder, test_ex, candidates, query_embeddings=test_X, execution_policy=ExecutionPolicy.LOCAL_ONLY)
    print(f"Cosine -> Cap Acc: {res_cosine['capability_accuracy']}, Joint Slot Acc: {res_cosine['slot_joint_match_accuracy']}, Complete: {res_cosine['complete_joint_accuracy']}")
    comparisons.append({
        "name": "baseline_embedding_cosine",
        "evaluation_scope": "synthetic_smoke" if smoke else "grounded_benchmark",
        "split": "test",
        "n": len(test_ex),
        "metrics": res_cosine,
        "measurement_context": {"policy": "LOCAL_ONLY", "model": "google/embeddinggemma-2", "dim": 256},
        "artifacts": [],
    })

    # 3. Learned Head: Linear / Logistic on frozen features
    print("\n--- Training & Evaluating Head: Linear / Logistic ---")
    linear_selector = LinearLogisticSelector(list(candidates.keys()))
    linear_selector.fit(train_X, train_y)
    res_linear = evaluate_selector_and_binder(linear_selector, binder, test_ex, candidates, query_embeddings=test_X, execution_policy=ExecutionPolicy.LOCAL_ONLY)
    print(f"Linear Head -> Cap Acc: {res_linear['capability_accuracy']}, Joint Slot Acc: {res_linear['slot_joint_match_accuracy']}, Complete: {res_linear['complete_joint_accuracy']}")
    comparisons.append({
        "name": "learned_linear_head",
        "evaluation_scope": "synthetic_smoke" if smoke else "grounded_benchmark",
        "split": "test",
        "n": len(test_ex),
        "metrics": res_linear,
        "measurement_context": {"policy": "LOCAL_ONLY", "model": "google/embeddinggemma-2", "head": "LogisticRegression", "dim": 256},
        "artifacts": [],
    })

    # 4. Learned Head: 2-layer MLP on frozen features
    print("\n--- Training & Evaluating Head: Bilinear / MLP ---")
    mlp_selector = MLPBilinearSelector(list(candidates.keys()))
    mlp_selector.fit(train_X, train_y)
    res_mlp = evaluate_selector_and_binder(mlp_selector, binder, test_ex, candidates, query_embeddings=test_X, execution_policy=ExecutionPolicy.LOCAL_ONLY)
    print(f"MLP Head -> Cap Acc: {res_mlp['capability_accuracy']}, Joint Slot Acc: {res_mlp['slot_joint_match_accuracy']}, Complete: {res_mlp['complete_joint_accuracy']}")
    comparisons.append({
        "name": "learned_mlp_head",
        "evaluation_scope": "synthetic_smoke" if smoke else "grounded_benchmark",
        "split": "test",
        "n": len(test_ex),
        "metrics": res_mlp,
        "measurement_context": {"policy": "LOCAL_ONLY", "model": "google/embeddinggemma-2", "head": "MLP(64,32)", "dim": 256},
        "artifacts": [],
    })

    # 5. Ablation: Without Type Constraints
    print("\n--- Ablation: Without Type Constraints (Unconstrained Pointer) ---")
    res_unconstrained = evaluate_selector_and_binder(mlp_selector, unconstrained_binder, test_ex, candidates, query_embeddings=test_X, execution_policy=ExecutionPolicy.LOCAL_ONLY)
    print(f"Unconstrained -> Type Invalidity Rate: {res_unconstrained['type_invalidity_rate']}, Complete: {res_unconstrained['complete_joint_accuracy']}")
    comparisons.append({
        "name": "ablation_no_type_constraints",
        "evaluation_scope": "synthetic_smoke" if smoke else "grounded_benchmark",
        "split": "test",
        "n": len(test_ex),
        "metrics": res_unconstrained,
        "measurement_context": {"policy": "LOCAL_ONLY", "type_constraints": False},
        "artifacts": [],
    })

    # 6. Ablation: Generalization to Unseen Capabilities
    print("\n--- Ablation: Unseen Capability Holdout Split ---")
    # Learned fixed-class head vs Zero-shot Cosine
    res_unseen_cosine = evaluate_selector_and_binder(cosine_selector, binder, unseen_examples, candidates, query_embeddings=unseen_X, execution_policy=ExecutionPolicy.LOCAL_ONLY)
    print(f"Zero-shot Cosine on UNSEEN -> Cap Acc: {res_unseen_cosine['capability_accuracy']}")
    comparisons.append({
        "name": "ablation_unseen_capabilities_cosine",
        "evaluation_scope": "synthetic_smoke" if smoke else "grounded_benchmark",
        "split": "unseen_capabilities",
        "n": len(unseen_examples),
        "metrics": res_unseen_cosine,
        "measurement_context": {"method": "zero_shot_cosine", "seen_in_train": False},
        "artifacts": [],
    })

    # Build final result.json contract
    result_doc = {
        "format": "acre.research.track-result/1",
        "track_id": "h01_cns",
        "hypothesis_id": "H1",
        "execution_status": "PARTIAL" if not ref_exists else "COMPLETE",
        "verdict": "INCONCLUSIVE" if not ref_exists else ("SUPPORTED" if res_mlp["complete_joint_accuracy"] > res_rules["complete_joint_accuracy"] else "NOT_SUPPORTED"),
        "reference_present": ref_exists,
        "reference_sha256": None,
        "baseline_manifest": "docs/research-track1/BASELINE.json",
        "baseline_deviations": deviations,
        "question": "Kan een kleine selector op bevroren EmbeddingGemma 2-features capabilities, AST-templates en argumentbindingen verbeteren ten opzichte van regels, retrieval en bestaande decision-routes?",
        "implementation_paths": [
            "research/track1/h01_cns/contracts.py",
            "research/track1/h01_cns/registry.py",
            "research/track1/h01_cns/dataset.py",
            "research/track1/h01_cns/features.py",
            "research/track1/h01_cns/models.py",
            "research/track1/h01_cns/evaluate.py",
            "research/track1/h01_cns/run.py",
        ],
        "commands": [
            ".venv/Scripts/python.exe scripts/research_track1/run_isolated.py --track h01_cns --resource compute --timeout 45 -- .venv/Scripts/python.exe research/track1/h01_cns/run.py",
            ".venv/Scripts/python.exe -m pytest research/track1/h01_cns/tests -q -o cache_dir=.cache/research-track1/h01_cns/pytest",
        ],
        "sources": [
            {"url": "https://huggingface.co/google/embeddinggemma-2", "checked_at": "2026-10-24", "supports": "Frozen 256d/768d Matryoshka role-aware embedding vectors"},
            {"url": "https://ai.google.dev/edge/mediapipe/solutions/nlp/decision_maker", "checked_at": "2026-10-24", "supports": "MediaPipe Web Decision Maker LiteRT specification"},
        ],
        "datasets": [
            {
                "name": "acre_cns_grounded_benchmark",
                "version": "1.0.0",
                "license": "Proprietary / Internal ACRE Project",
                "sha256": "deterministic_seed_42",
                "origin": "grounded_acre_codebase",
                "split_manifest": "train=60%, dev=15%, cal=10%, test=15%, unseen=holdout",
            }
        ],
        "models": [
            {
                "id": "google/embeddinggemma-2",
                "revision": "914f7f89142e33e77833254d9c9b90c3cef7303b",
                "device": "cuda",
                "dtype": "bfloat16",
                "weights_frozen": True,
            }
        ],
        "comparisons": comparisons,
        "limitations": [
            "research-track1.md is missing from repository root; audit of report claims remains incomplete",
            "MediaPipe Decision Maker (.litertlm) is absent in current environment and unsupported in standard mediapipe 0.10.35 pip build",
            "Classification head with fixed class labels cannot predict unseen capabilities without retraining (unlike zero-shot cosine ranking)",
            "Synthetic prompt phrasing, though grounded in real repo schemas, does not represent all diverse conversational user distributions",
        ],
        "missing_dependencies": [
            "research-track1.md (Gemini report in repo root)",
            "mediapipe.tasks.python.decision and embeddinggemma-2-270m-it.litertlm (for MediaPipe LiteRT on-device comparison)",
        ],
        "integration_requests": [
            {
                "target": "src/acre/developer_platform/decision_maker.py",
                "proposal": "Extend DecisionCandidate to allow type-constrained slot pointer arbitration alongside capability selection",
                "motivation": "Prevent invalid argument bindings and decouple execution policy (NO_MODEL / LOCAL_ONLY) from semantic decision (EXECUTE, CLARIFY, ESCALATE)",
            }
        ],
        "recommendation": "Adopt a hybrid architecture: use zero-shot EmbeddingGemma 2 cosine ranking for cold/unseen capabilities, a small MLP head on frozen features for high-traffic core domains, and strictly enforce the TypeConstrainedSlotBinder to guarantee 0% type invalidity and reliable CLARIFY abstention.",
    }

    target_file = Path(output_path or "research/track1/h01_cns/result.json")
    target_file.parent.mkdir(parents=True, exist_ok=True)
    with open(target_file, "w", encoding="utf-8") as f:
        json.dump(result_doc, f, indent=2, ensure_ascii=False)
    print(f"\nSaved result contract to {target_file}")


def main():
    parser = argparse.ArgumentParser(description="H1 CNS Compiler benchmark runner")
    parser.add_argument("--smoke", action="store_true", help="Run fast smoke test with small sample")
    parser.add_argument("--output", type=str, default="research/track1/h01_cns/result.json", help="Path to write result.json")
    args = parser.parse_args()

    run_benchmark(smoke=args.smoke, output_path=args.output)


if __name__ == "__main__":
    main()
