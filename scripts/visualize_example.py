"""
Visualizes step-by-step hypothesis deduction on evaluation examples.
Displays ASCII viability bars at each step alongside ground truth.
"""

from __future__ import annotations
import os
import sys
import json
import argparse
import torch
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.models import build_model
from src.data.dataset import DeductionDataset, collate_deduction_batch
from src.evaluation.visualizer import format_trajectory_cli


def visualize_checkpoint_examples(
    checkpoint_path: str,
    model_type: str,
    jsonl_path: str,
    cached_emb_path: Optional[str] = None,
    num_examples: int = 10,
    device: str = "cpu",
) -> None:
    """
    Loads model checkpoint and visualizes step-by-step deduction on evaluation examples.
    """
    dataset = DeductionDataset(jsonl_path, cached_embeddings_path=cached_emb_path, max_samples=num_examples)
    loader = torch.utils.data.DataLoader(dataset, batch_size=1, shuffle=False, collate_fn=collate_deduction_batch)

    # Build and load model
    model = build_model(
        model_type=model_type,
        input_dim=384,
        hidden_dim=256,
        proj_dim=256,
        num_recurrent_steps=4,
        monotonic_refinement=True,
    ).to(device)

    if os.path.exists(checkpoint_path):
        ckpt = torch.load(checkpoint_path, map_location=device, weights_only=False)
        model.load_state_dict(ckpt["model_state_dict"])
        print(f"[+] Loaded weights from {checkpoint_path}")
    else:
        print(f"[!] Warning: Checkpoint not found at {checkpoint_path}, using randomly initialized model.")

    model.eval()

    print("\n" + "#" * 75)
    print(f"# HYPOTHESIS DEDUCTION TRAJECTORY VISUALIZATION ({model_type.upper()})")
    print("#" * 75 + "\n")

    with torch.no_grad():
        for idx, batch in enumerate(loader):
            batch_device = {
                k: v.to(device) if isinstance(v, torch.Tensor) else v
                for k, v in batch.items()
            }

            outputs = model(
                state_embeddings=batch_device["state_embeddings"],
                candidate_embeddings=batch_device["candidate_embeddings"],
                candidate_mask=batch_device["candidate_mask"],
            )

            # Extract trajectory
            traj_viab = outputs["trajectory_viability"][0].cpu().numpy()  # [T, max_K]
            contra_probs = outputs.get("trajectory_contradiction", None)
            if contra_probs is not None:
                contra_probs = contra_probs[0].cpu().numpy()

            record = dataset.records[idx]
            cli_text = format_trajectory_cli(record, traj_viab, contra_probs)
            print(cli_text)
            print()


def main():
    parser = argparse.ArgumentParser(description="Visualize Step-by-Step Deduction Trajectories")
    parser.add_argument("--checkpoint", type=str, required=True, help="Path to model checkpoint")
    parser.add_argument("--model", type=str, default="lattice", choices=["contrastive", "interaction", "recurrent", "lattice"])
    parser.add_argument("--jsonl", type=str, default="data/smoke/test_id.jsonl")
    parser.add_argument("--cached_emb", type=str, default="data/smoke/test_id_embeddings.pt")
    parser.add_argument("--num_examples", type=int, default=5)
    parser.add_argument("--device", type=str, default="cpu")
    args = parser.parse_args()

    visualize_checkpoint_examples(
        checkpoint_path=args.checkpoint,
        model_type=args.model,
        jsonl_path=args.jsonl,
        cached_emb_path=args.cached_emb,
        num_examples=args.num_examples,
        device=args.device,
    )


if __name__ == "__main__":
    main()
