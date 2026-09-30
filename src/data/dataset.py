"""
PyTorch Dataset and Collation for Contrastive Lattice Deduction.

Handles variable candidate counts (K=4..32), dynamic trajectory lengths,
and both Online (text) and Cached (precomputed tensor) embedding modes.
"""

from __future__ import annotations
import os
import json
import torch
from torch.utils.data import Dataset
from typing import List, Dict, Any, Optional, Tuple


class DeductionDataset(Dataset):
    """
    Dataset representing multi-step hypothesis elimination problems.
    Can load directly from JSONL files, optionally with precomputed embeddings.
    """

    def __init__(
        self,
        jsonl_path: str,
        cached_embeddings_path: Optional[str] = None,
        max_samples: Optional[int] = None,
    ):
        self.jsonl_path = jsonl_path
        self.cached_embeddings_path = cached_embeddings_path
        self.records: List[Dict[str, Any]] = []

        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    self.records.append(json.loads(line))
                    if max_samples and len(self.records) >= max_samples:
                        break

        self.cached_tensors: Optional[Dict[str, Any]] = None
        if cached_embeddings_path and os.path.exists(cached_embeddings_path):
            self.cached_tensors = torch.load(cached_embeddings_path, map_location="cpu", weights_only=True)

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, idx: int) -> Dict[str, Any]:
        record = self.records[idx]
        pid = record["problem_id"]

        item: Dict[str, Any] = {
            "problem_id": pid,
            "domain": record.get("domain", "unknown"),
            "state_text": record["state"] + " " + " ".join(record.get("evidence", [])),
            "raw_state": record["state"],
            "raw_evidence": record.get("evidence", []),
            "candidate_texts": record["candidates"],
            "viable_indices": record["viable_candidates"],
            "eliminated_indices": record["eliminated_candidates"],
            "contradiction": float(record.get("contradiction", False)),
            "is_uncertain": float(record.get("is_uncertain", False)),
            "reasoning_depth": record.get("reasoning_depth", 1),
            "steps": record.get("steps", []),
        }

        if self.cached_tensors is not None and pid in self.cached_tensors:
            cached = self.cached_tensors[pid]
            item["state_embedding"] = cached["state_embedding"]  # [D]
            item["candidate_embeddings"] = cached["candidate_embeddings"]  # [K, D]
            if "step_evidence_embeddings" in cached:
                item["step_evidence_embeddings"] = cached["step_evidence_embeddings"]

        return item


def collate_deduction_batch(batch: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Collate variable-length candidate problems into padded tensors.
    """
    batch_size = len(batch)
    candidate_counts = [len(item["candidate_texts"]) for item in batch]
    max_k = max(candidate_counts)

    # Calculate max steps across trajectory
    step_counts = [len(item["steps"]) if item["steps"] else 1 for item in batch]
    max_steps = max(step_counts)

    has_cached = "state_embedding" in batch[0]
    embedding_dim = batch[0]["state_embedding"].shape[-1] if has_cached else 0

    candidate_mask = torch.zeros(batch_size, max_k, dtype=torch.bool)
    target_viable = torch.zeros(batch_size, max_k, dtype=torch.float32)
    target_step_viable = torch.zeros(batch_size, max_steps, max_k, dtype=torch.float32)
    step_mask = torch.zeros(batch_size, max_steps, dtype=torch.bool)

    target_contradiction = torch.zeros(batch_size, dtype=torch.float32)
    target_uncertain = torch.zeros(batch_size, dtype=torch.float32)

    if has_cached:
        state_embeddings = torch.zeros(batch_size, embedding_dim, dtype=torch.float32)
        candidate_embeddings = torch.zeros(batch_size, max_k, embedding_dim, dtype=torch.float32)

    state_texts = []
    candidate_texts_batch = []
    pids = []
    domains = []

    for b_idx, item in enumerate(batch):
        pids.append(item["problem_id"])
        domains.append(item["domain"])
        state_texts.append(item["state_text"])
        candidate_texts_batch.append(item["candidate_texts"])

        k = len(item["candidate_texts"])
        candidate_mask[b_idx, :k] = True

        # Final viable set
        for v_idx in item["viable_indices"]:
            if v_idx < k:
                target_viable[b_idx, v_idx] = 1.0

        target_contradiction[b_idx] = item["contradiction"]
        target_uncertain[b_idx] = item["is_uncertain"]

        # Trajectory steps
        steps = item.get("steps", [])
        if steps:
            for s_idx, s in enumerate(steps):
                step_mask[b_idx, s_idx] = True
                for v_idx in s["viable_candidate_indices"]:
                    if v_idx < k:
                        target_step_viable[b_idx, s_idx, v_idx] = 1.0
        else:
            step_mask[b_idx, 0] = True
            target_step_viable[b_idx, 0, :k] = target_viable[b_idx, :k]

        if has_cached:
            state_embeddings[b_idx] = item["state_embedding"]
            cand_emb = item["candidate_embeddings"]
            candidate_embeddings[b_idx, :cand_emb.shape[0]] = cand_emb

    result: Dict[str, Any] = {
        "problem_ids": pids,
        "domains": domains,
        "state_texts": state_texts,
        "candidate_texts": candidate_texts_batch,
        "candidate_mask": candidate_mask,
        "target_viable": target_viable,
        "target_step_viable": target_step_viable,
        "step_mask": step_mask,
        "target_contradiction": target_contradiction,
        "target_uncertain": target_uncertain,
        "max_k": max_k,
        "max_steps": max_steps,
    }

    if has_cached:
        result["state_embeddings"] = state_embeddings
        result["candidate_embeddings"] = candidate_embeddings

    return result
