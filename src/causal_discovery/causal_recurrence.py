"""
Recurrence Deep-Dive & Multi-Hop Contextual Analysis for CR-LDT V8.

Evaluates whether System E's recurrent message-passing provides genuine multi-hop value over
System D's pairwise bilinear model:
1. Matched tasks: Pairwise-solvable vs Context-required vs Multi-hop-required.
2. Recurrent depth scaling: T in [1, 2, 4, 8, 16].
3. Recurrent ablations: GNN vs T=1 vs disabled messages vs random weights vs neighbor permutation.
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple, Any, Optional
import torch
import torch.nn as nn
import torch.nn.functional as F

from src.discovery.learned_proposer import DedicatedRelationProposer, RecurrentGraphProposer


class RecurrenceStudyRunner:
    """
    Executes controlled experiments isolating recurrence, context depth, and multi-hop reasoning.
    """

    def __init__(self, in_dim: int = 64, hidden_dim: int = 64, device: str = "cpu"):
        self.device = device
        self.pairwise_model = DedicatedRelationProposer(in_dim=in_dim, hidden_dim=hidden_dim).to(device)
        self.recurrent_model = RecurrentGraphProposer(in_dim=in_dim, hidden_dim=hidden_dim, num_hops=2).to(device)
        self.pairwise_model.eval()
        self.recurrent_model.eval()

    def generate_task_data(
        self,
        task_type: str, # "pairwise", "context_1hop", "multihop_2plus"
        num_graphs: int = 20,
        nodes_per_graph: int = 8,
        dim: int = 64,
        seed: int = 42,
    ) -> List[Dict[str, Any]]:
        """
        Generates controlled synthetic graphs where the causal link u -> v:
        - pairwise: depends solely on u and v features.
        - context_1hop: depends on whether u has an active neighbor w (u <- w).
        - multihop_2plus: depends on a 2-hop distant ancestor (x -> w -> u -> v).
        """
        random.seed(seed)
        torch.manual_seed(seed)
        datasets = []

        for g_idx in range(num_graphs):
            embs = torch.randn(1, nodes_per_graph, dim, device=self.device)
            # Normalize
            embs = F.normalize(embs, p=2, dim=-1)

            # Build adjacency
            # 0 -> 1 -> 2 -> 3
            edges_src = []
            edges_dst = []
            for i in range(nodes_per_graph - 1):
                edges_src.append(i)
                edges_dst.append(i + 1)

            edge_index = torch.tensor([[edges_src, edges_dst]], dtype=torch.long, device=self.device)
            edge_mask = torch.ones((1, len(edges_src)), dtype=torch.bool, device=self.device)

            # Target edge to evaluate: (u=2, v=3)
            # Label depends on task_type:
            if task_type == "pairwise":
                # Label depends only on dot product of 2 and 3
                label = 1 if float(torch.dot(embs[0, 2], embs[0, 3])) > 0.0 else 0
            elif task_type == "context_1hop":
                # Label depends on node 1 (immediate neighbor of 2)
                label = 1 if float(torch.dot(embs[0, 1], embs[0, 2])) > 0.0 else 0
            elif task_type == "multihop_2plus":
                # Label depends on node 0 (2 hops away from 2)
                label = 1 if float(torch.dot(embs[0, 0], embs[0, 2])) > 0.0 else 0
            else:
                label = 1

            datasets.append({
                "node_embs": embs,
                "edge_index": edge_index,
                "edge_mask": edge_mask,
                "target_u": 2,
                "target_v": 3,
                "label": label,
            })

        return datasets

    def evaluate_depth_scaling(
        self,
        test_dataset: List[Dict[str, Any]],
        depths: List[int] = [1, 2, 4, 8, 16],
    ) -> List[Dict[str, Any]]:
        """Evaluates System E across recurrence steps T in [1, 2, 4, 8, 16]."""
        results = []

        for T in depths:
            # Reconstruct GNN with num_hops = T
            gnn = RecurrentGraphProposer(in_dim=64, hidden_dim=64, num_hops=T).to(self.device)
            gnn.eval()

            correct = 0
            total = len(test_dataset)
            scores = []
            labels = []

            with torch.no_grad():
                for item in test_dataset:
                    ctx = gnn(item["node_embs"], item["edge_index"], item["edge_mask"])
                    u_emb = ctx[0, item["target_u"]].unsqueeze(0)
                    v_emb = ctx[0, item["target_v"]].unsqueeze(0)
                    score = float(gnn.scorer(u_emb, v_emb).item())
                    pred = 1 if score >= 0.50 else 0
                    if pred == item["label"]:
                        correct += 1
                    scores.append(score)
                    labels.append(item["label"])

            acc = correct / max(1, total)
            results.append({
                "recurrent_steps_T": T,
                "accuracy": round(acc, 4),
                "num_samples": total,
            })

        return results
