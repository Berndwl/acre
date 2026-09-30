"""
CLI script to run the Active Information Acquisition Experiment.
"""

from __future__ import annotations
import os
import sys
import argparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.active_learning.benchmark import run_active_benchmark


def main():
    parser = argparse.ArgumentParser(description="Active Information Acquisition Benchmark")
    parser.add_argument("--episodes", type=int, default=150, help="Number of diagnostic episodes")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out_dir", type=str, default="results/active_info_study")
    args = parser.parse_args()

    run_active_benchmark(
        num_episodes=args.episodes,
        seed=args.seed,
        output_dir=args.out_dir,
    )


if __name__ == "__main__":
    main()
