"""
Precomputes and caches state and candidate embeddings for lightning-fast training.
"""

from __future__ import annotations
import os
import sys
import glob
import json
import argparse
import torch
from tqdm import tqdm
from typing import Dict, Any, List

# Add workspace root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.models.backbone import SemanticBackbone


def cache_file_embeddings(
    jsonl_path: str,
    output_path: str,
    backbone: SemanticBackbone,
    batch_size: int = 64,
) -> None:
    """
    Reads a JSONL file, computes backbone embeddings for state and candidates,
    and saves to a PyTorch tensor checkpoint.
    """
    records: List[Dict[str, Any]] = []
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))

    if not records:
        print(f"[!] Warning: No records found in {jsonl_path}")
        return

    print(f"[*] Processing {len(records)} records from {os.path.basename(jsonl_path)}...")

    # Collect texts
    state_texts = []
    for r in records:
        full_state = r["state"] + " " + " ".join(r.get("evidence", []))
        state_texts.append(full_state)

    # Encode all states
    state_embeddings = backbone.encode_texts(state_texts, batch_size=batch_size)  # [N, D]

    # Collect and encode candidates
    all_candidate_texts = []
    sample_offsets = [0]
    for r in records:
        cands = r["candidates"]
        all_candidate_texts.extend(cands)
        sample_offsets.append(sample_offsets[-1] + len(cands))

    cand_embeddings = backbone.encode_texts(all_candidate_texts, batch_size=batch_size)  # [Total_Cands, D]

    # Organize by problem_id
    cached_dict: Dict[str, Dict[str, torch.Tensor]] = {}
    for i, r in enumerate(records):
        pid = r["problem_id"]
        s_emb = state_embeddings[i]
        start_idx = sample_offsets[i]
        end_idx = sample_offsets[i + 1]
        c_emb = cand_embeddings[start_idx:end_idx]

        cached_dict[pid] = {
            "state_embedding": s_emb,
            "candidate_embeddings": c_emb,
        }

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    torch.save(cached_dict, output_path)
    print(f"[+] Cached embeddings saved to {output_path} ({os.path.getsize(output_path) / 1024 / 1024:.2f} MB)")


def main():
    parser = argparse.ArgumentParser(description="Cache Backbone Embeddings for Benchmark Datasets")
    parser.add_argument("--data_dir", type=str, default="data/tiny", help="Directory containing JSONL splits")
    parser.add_argument("--output_dir", type=str, default=None, help="Directory to save cached tensors")
    parser.add_argument("--model", type=str, default="sentence-transformers/all-MiniLM-L6-v2")
    parser.add_argument("--batch_size", type=int, default=64)
    parser.add_argument("--device", type=str, default="cpu")
    args = parser.parse_args()

    out_dir = args.output_dir if args.output_dir else args.data_dir
    os.makedirs(out_dir, exist_ok=True)

    print(f"[*] Initializing Semantic Backbone: {args.model} on {args.device}...")
    backbone = SemanticBackbone(model_name=args.model, freeze=True, device=args.device)

    jsonl_files = glob.glob(os.path.join(args.data_dir, "*.jsonl"))
    if not jsonl_files:
        print(f"[!] Error: No JSONL files found in {args.data_dir}")
        sys.exit(1)

    for jf in jsonl_files:
        base_name = os.path.splitext(os.path.basename(jf))[0]
        out_path = os.path.join(out_dir, f"{base_name}_embeddings.pt")
        cache_file_embeddings(jf, out_path, backbone, batch_size=args.batch_size)

    print(f"[+] All embeddings successfully cached in {out_dir}")


if __name__ == "__main__":
    main()
