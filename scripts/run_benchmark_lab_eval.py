"""
ACRE Benchmark Lab: Comprehensive Evaluation Script.
Executes multi-seed evaluation across all 11 registered domains and key agents,
persisting per-benchmark CSVs and generating results/benchmarks/aggregate.csv.
"""

from __future__ import annotations
import os
import csv
import sys
import time

from src.acre.benchmarks.core.registry import registry
from src.acre.benchmarks.core.runner import BenchmarkRunner
from src.acre.benchmarks.core.environment import EvaluationMode


def run_comprehensive_evaluation():
    print("=" * 70)
    print("ACRE BENCHMARK LAB: RUNNING CROSS-DOMAIN EVALUATION")
    print("=" * 70)

    runner = BenchmarkRunner(results_dir="results/benchmarks")
    environments = registry.list_all()

    agents_to_evaluate = [
        "Random",
        "Qwen Only",
        "Qwen + Raw Memory",
        "ACRE Fresh",
        "ACRE Persistent",
        "ACRE + Skills",
        "Adaptive ACRE",
        "Oracle",
    ]

    aggregate_rows = []
    total_episodes_run = 0

    for meta in environments:
        env_id = meta.id
        print(f"\nEvaluating Benchmark: {meta.name} ({env_id})...")
        env = registry.create(env_id)

        # Evaluate agents
        for agent_name in agents_to_evaluate:
            if agent_name not in meta.supported_agents and agent_name != "Adaptive ACRE":
                continue

            agent = runner.get_agent_by_name(agent_name)

            # Test Semantic Mode (10 seeds)
            batch_result = runner.run_batch(
                environment=env,
                agent=agent,
                seed_count=10,
                mode=EvaluationMode.SEMANTIC,
            )
            total_episodes_run += 10
            score_stats = batch_result["score_stats"]
            succ_stats = batch_result["success_rate_stats"]
            steps_stats = batch_result["steps_stats"]
            cost_stats = batch_result["cost_stats"]
            tok_stats = batch_result["token_stats"]

            aggregate_rows.append({
                "benchmark_id": env_id,
                "environment_name": meta.name,
                "agent_name": agent_name,
                "mode": "SEMANTIC",
                "seeds_evaluated": batch_result["seed_count"],
                "success_rate": round(succ_stats["mean"], 3),
                "mean_score": score_stats["mean"],
                "median_score": score_stats["median"],
                "std_score": score_stats["std"],
                "ci_low": score_stats["ci_low"],
                "ci_high": score_stats["ci_high"],
                "mean_steps": steps_stats["mean"],
                "mean_cost": cost_stats["mean"],
                "mean_tokens": round(tok_stats["mean"], 1),
            })

            # Test Anonymous mode if supported
            if meta.supports_anonymous_mode and agent_name in ["Adaptive ACRE", "ACRE Fresh", "Qwen Only"]:
                anon_batch = runner.run_batch(
                    environment=env,
                    agent=agent,
                    seed_count=5,
                    mode=EvaluationMode.ANONYMOUS,
                )
                total_episodes_run += 5
                a_score = anon_batch["score_stats"]
                a_succ = anon_batch["success_rate_stats"]
                a_steps = anon_batch["steps_stats"]
                a_cost = anon_batch["cost_stats"]
                a_tok = anon_batch["token_stats"]

                aggregate_rows.append({
                    "benchmark_id": env_id,
                    "environment_name": meta.name,
                    "agent_name": agent_name,
                    "mode": "ANONYMOUS",
                    "seeds_evaluated": anon_batch["seed_count"],
                    "success_rate": round(a_succ["mean"], 3),
                    "mean_score": a_score["mean"],
                    "median_score": a_score["median"],
                    "std_score": a_score["std"],
                    "ci_low": a_score["ci_low"],
                    "ci_high": a_score["ci_high"],
                    "mean_steps": a_steps["mean"],
                    "mean_cost": a_cost["mean"],
                    "mean_tokens": round(a_tok["mean"], 1),
                })

            # Test Remapped mode if supported
            if meta.supports_remapped_mode and agent_name in ["Adaptive ACRE", "ACRE + Skills", "Qwen Only"]:
                remap_batch = runner.run_batch(
                    environment=env,
                    agent=agent,
                    seed_count=5,
                    mode=EvaluationMode.REMAPPED,
                )
                total_episodes_run += 5
                r_score = remap_batch["score_stats"]
                r_succ = remap_batch["success_rate_stats"]
                r_steps = remap_batch["steps_stats"]
                r_cost = remap_batch["cost_stats"]
                r_tok = remap_batch["token_stats"]

                aggregate_rows.append({
                    "benchmark_id": env_id,
                    "environment_name": meta.name,
                    "agent_name": agent_name,
                    "mode": "REMAPPED",
                    "seeds_evaluated": remap_batch["seed_count"],
                    "success_rate": round(r_succ["mean"], 3),
                    "mean_score": r_score["mean"],
                    "median_score": r_score["median"],
                    "std_score": r_score["std"],
                    "ci_low": r_score["ci_low"],
                    "ci_high": r_score["ci_high"],
                    "mean_steps": r_steps["mean"],
                    "mean_cost": r_cost["mean"],
                    "mean_tokens": round(r_tok["mean"], 1),
                })

    # Save aggregate.csv
    agg_csv = os.path.join(runner.results_dir, "aggregate.csv")
    with open(agg_csv, "w", newline="", encoding="utf-8") as f:
        fieldnames = [
            "benchmark_id", "environment_name", "agent_name", "mode", "seeds_evaluated",
            "success_rate", "mean_score", "median_score", "std_score", "ci_low", "ci_high",
            "mean_steps", "mean_cost", "mean_tokens"
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(aggregate_rows)

    print(f"\n[DONE] Completed evaluation: {total_episodes_run} episodes run across 11 benchmarks.")
    print(f"Persisted individual episode logs in results/benchmarks/<benchmark_id>/episodes.csv")
    print(f"Persisted aggregate matrix in {agg_csv}")


if __name__ == "__main__":
    run_comprehensive_evaluation()
