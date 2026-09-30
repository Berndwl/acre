"""
Procedural Dataset Generator for Contrastive Lattice Deduction.

Generates deterministic synthetic benchmarks with multi-step trajectory supervision,
hard negatives, anti-shortcut randomization, and comprehensive OOD splits.
"""

from __future__ import annotations
import os
import json
import random
import argparse
from typing import List, Dict, Any, Optional
from .domains import ALL_DOMAINS, BaseDomain
from .logic_engine import TrajectoryRecord, StepState


def generate_dataset_split(
    domains: List[str],
    num_samples: int,
    seed: int = 42,
    min_candidates: int = 4,
    max_candidates: int = 8,
    min_depth: int = 1,
    max_depth: int = 4,
    num_distractors: int = 1,
    allow_contradiction: bool = True,
    allow_uncertainty: bool = True,
    unseen_entities: bool = False,
    unseen_rule_combos: bool = False,
) -> List[Dict[str, Any]]:
    """
    Generates a deterministic dataset split across specified domains.
    """
    rng = random.Random(seed)
    domain_instances: Dict[str, BaseDomain] = {d: ALL_DOMAINS[d]() for d in domains}

    records: List[Dict[str, Any]] = []

    for idx in range(num_samples):
        domain_name = rng.choice(domains)
        domain = domain_instances[domain_name]

        n_cand = rng.randint(min_candidates, max_candidates)
        depth = rng.randint(min_depth, max_depth)

        problem_id = f"{domain_name}_{seed}_{idx:06d}"

        trajectory: TrajectoryRecord = domain.generate_problem(
            rng=rng,
            problem_id=problem_id,
            num_candidates=n_cand,
            reasoning_depth=depth,
            num_distractors=num_distractors,
            allow_contradiction=allow_contradiction,
            allow_uncertainty=allow_uncertainty,
            unseen_entities=unseen_entities,
            unseen_rule_combos=unseen_rule_combos,
        )

        # Anti-shortcut: Shuffle candidates to ensure label invariance to position
        cand_indices = list(range(len(trajectory.all_candidates)))
        rng.shuffle(cand_indices)
        shuffled_candidates = [trajectory.all_candidates[i] for i in cand_indices]
        id_to_shuffled_idx = {c.id: i for i, c in enumerate(shuffled_candidates)}

        # Textual verbalizations
        state_text = trajectory.state_description
        candidate_texts = [domain.candidate_to_text(c, rng) for c in shuffled_candidates]
        evidence_texts = [domain.evidence_to_text(e, rng) for e in trajectory.all_evidence]

        # Step trajectories with shuffled indices
        step_dicts = []
        for step in trajectory.steps:
            viable_indices = sorted([id_to_shuffled_idx[cid] for cid in step.viable_hypothesis_ids if cid in id_to_shuffled_idx])
            elim_indices = sorted([id_to_shuffled_idx[cid] for cid in step.eliminated_hypothesis_ids if cid in id_to_shuffled_idx])
            step_dicts.append({
                "step_index": step.step_index,
                "viable_candidate_indices": viable_indices,
                "eliminated_candidate_indices": elim_indices,
                "is_contradiction": len(viable_indices) == 0,
                "is_unique": len(viable_indices) == 1,
                "is_uncertain": len(viable_indices) > 1,
            })

        final_step = step_dicts[-1]

        records.append({
            "problem_id": problem_id,
            "domain": domain_name,
            "state": state_text,
            "evidence": evidence_texts,
            "candidates": candidate_texts,
            "viable_candidates": final_step["viable_candidate_indices"],
            "eliminated_candidates": final_step["eliminated_candidate_indices"],
            "contradiction": final_step["is_contradiction"],
            "is_uncertain": final_step["is_uncertain"],
            "num_candidates": len(candidate_texts),
            "num_evidence": len(evidence_texts),
            "reasoning_depth": depth,
            "steps": step_dicts,
            "metadata": trajectory.metadata,
        })

    return records


def save_jsonl(records: List[Dict[str, Any]], filepath: str) -> None:
    """Save records to a JSONL file."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def generate_benchmark_suite(
    output_dir: str,
    preset: str = "tiny",
    seed: int = 42,
) -> Dict[str, str]:
    """
    Generates the entire suite including ID train/val/test and all OOD splits:
    - OOD-1: unseen entities
    - OOD-2: longer reasoning depth (5-8)
    - OOD-3: more candidates (16-24)
    - OOD-5: held-out domain (train circuit, software, science -> test pipeline)
    """
    scale_configs = {
        "smoke": {
            "train_size": 800,
            "val_size": 200,
            "test_size": 200,
            "ood_size": 150,
        },
        "tiny": {
            "train_size": 4000,
            "val_size": 800,
            "test_size": 800,
            "ood_size": 500,
        },
        "small": {
            "train_size": 35000,
            "val_size": 5000,
            "test_size": 5000,
            "ood_size": 2000,
        },
        "medium": {
            "train_size": 150000,
            "val_size": 15000,
            "test_size": 15000,
            "ood_size": 5000,
        },
    }

    cfg = scale_configs.get(preset, scale_configs["tiny"])
    print(f"[*] Generating benchmark suite preset='{preset}' into '{output_dir}' (seed={seed})...")

    # In-Distribution (ID) domains: circuit, software, science
    id_domains = ["circuit", "software", "science"]
    held_out_domains = ["pipeline"]

    paths = {}

    # 1. ID Train
    train_records = generate_dataset_split(
        domains=id_domains,
        num_samples=cfg["train_size"],
        seed=seed,
        min_candidates=4,
        max_candidates=8,
        min_depth=1,
        max_depth=4,
    )
    p = os.path.join(output_dir, "train.jsonl")
    save_jsonl(train_records, p)
    paths["train"] = p

    # 2. ID Val
    val_records = generate_dataset_split(
        domains=id_domains,
        num_samples=cfg["val_size"],
        seed=seed + 1,
        min_candidates=4,
        max_candidates=8,
        min_depth=1,
        max_depth=4,
    )
    p = os.path.join(output_dir, "val.jsonl")
    save_jsonl(val_records, p)
    paths["val"] = p

    # 3. ID Test
    test_records = generate_dataset_split(
        domains=id_domains,
        num_samples=cfg["test_size"],
        seed=seed + 2,
        min_candidates=4,
        max_candidates=8,
        min_depth=1,
        max_depth=4,
    )
    p = os.path.join(output_dir, "test_id.jsonl")
    save_jsonl(test_records, p)
    paths["test_id"] = p

    # 4. OOD-1: Unseen entities
    ood_entities = generate_dataset_split(
        domains=id_domains,
        num_samples=cfg["ood_size"],
        seed=seed + 10,
        min_candidates=4,
        max_candidates=8,
        min_depth=1,
        max_depth=4,
        unseen_entities=True,
    )
    p = os.path.join(output_dir, "ood_entities.jsonl")
    save_jsonl(ood_entities, p)
    paths["ood_entities"] = p

    # 5. OOD-2: Longer reasoning depth (depth 5 - 8)
    ood_depth = generate_dataset_split(
        domains=id_domains,
        num_samples=cfg["ood_size"],
        seed=seed + 20,
        min_candidates=4,
        max_candidates=8,
        min_depth=5,
        max_depth=8,
    )
    p = os.path.join(output_dir, "ood_depth.jsonl")
    save_jsonl(ood_depth, p)
    paths["ood_depth"] = p

    # 6. OOD-3: More candidates (12 - 20)
    ood_candidates = generate_dataset_split(
        domains=id_domains,
        num_samples=cfg["ood_size"],
        seed=seed + 30,
        min_candidates=12,
        max_candidates=20,
        min_depth=1,
        max_depth=4,
    )
    p = os.path.join(output_dir, "ood_candidates.jsonl")
    save_jsonl(ood_candidates, p)
    paths["ood_candidates"] = p

    # 7. OOD-4: Compositional Transfer (unseen multi-hop rule chains)
    ood_compositional = generate_dataset_split(
        domains=id_domains,
        num_samples=cfg["ood_size"],
        seed=seed + 50,
        min_candidates=4,
        max_candidates=8,
        min_depth=3,
        max_depth=6,
        unseen_rule_combos=True,
    )
    p = os.path.join(output_dir, "ood_compositional.jsonl")
    save_jsonl(ood_compositional, p)
    paths["ood_compositional"] = p

    # 8. OOD-5: Held-out domain (pipeline)
    ood_heldout = generate_dataset_split(
        domains=held_out_domains,
        num_samples=cfg["ood_size"],
        seed=seed + 40,
        min_candidates=4,
        max_candidates=8,
        min_depth=1,
        max_depth=4,
    )
    p = os.path.join(output_dir, "ood_heldout_domain.jsonl")
    save_jsonl(ood_heldout, p)
    paths["ood_heldout_domain"] = p

    print(f"[+] Dataset generation complete. Generated {len(paths)} splits:")
    for k, v in paths.items():
        print(f"    - {k}: {v}")

    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate Procedural Lattice Deduction Benchmark")
    parser.add_argument("--preset", type=str, default="tiny", choices=["smoke", "tiny", "small", "medium"])
    parser.add_argument("--out_dir", type=str, default="data/tiny")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    generate_benchmark_suite(output_dir=args.out_dir, preset=args.preset, seed=args.seed)
