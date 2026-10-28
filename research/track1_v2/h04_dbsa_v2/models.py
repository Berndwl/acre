"""Neural architectures for schema matching: Gated MLP pairwise affinity scorer.
"""

from __future__ import annotations

import random
from typing import Dict, List, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

from research.track1_v2.h04_dbsa_v2.contracts import SchemaMatchingProblem
from research.track1_v2.h04_dbsa_v2.features import extract_pair_features


class GatedMLP(nn.Module):
    """Gated Multi-Layer Perceptron for dynamic feature interaction."""

    def __init__(self, input_dim: int = 8, hidden_dim: int = 32) -> None:
        super().__init__()
        self.fc_gate = nn.Linear(input_dim, hidden_dim)
        self.fc_feat = nn.Linear(input_dim, hidden_dim)
        self.fc_out = nn.Linear(hidden_dim, 1)

        self.sigmoid = nn.Sigmoid()
        self.relu = nn.ReLU()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        gate = self.sigmoid(self.fc_gate(x))
        feat = self.relu(self.fc_feat(x))
        gated = gate * feat
        out = self.sigmoid(self.fc_out(gated))
        return out


def train_gated_mlp(
    train_problems: List[SchemaMatchingProblem],
    col_embeddings: Dict[Tuple[str, str], List[float]],
    epochs: int = 60,
    lr: float = 0.02,
    seed: int = 42,
) -> GatedMLP:
    """Train the Gated MLP scorer on train split schema problems with class-balanced weighting."""
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)

    X_list: List[np.ndarray] = []
    y_list: List[float] = []

    for prob in train_problems:
        src_table = prob.source_table
        tgt_table = prob.target_table
        gt_map = {gt.source_column: gt.target_column for gt in prob.ground_truth if gt.target_column is not None}

        for sc_name in src_table.column_names:
            sp = src_table.columns[sc_name]
            expected_tgt = gt_map.get(sc_name)
            for tc_name in tgt_table.column_names:
                tp = tgt_table.columns[tc_name]
                feat = extract_pair_features(sp, src_table, tp, tgt_table, col_embeddings)
                X_list.append(feat)
                is_match = 1.0 if (expected_tgt == tc_name) else 0.0
                y_list.append(is_match)

    if not X_list:
        model = GatedMLP()
        model.eval()
        return model

    X_train = torch.tensor(np.array(X_list), dtype=torch.float32)
    y_train = torch.tensor(np.array(y_list), dtype=torch.float32).unsqueeze(1)

    n_pos = float(torch.sum(y_train == 1.0).item())
    n_neg = float(torch.sum(y_train == 0.0).item())
    pos_weight = max(1.0, n_neg / max(n_pos, 1.0))

    # Weight positive errors to handle class imbalance
    sample_weights = torch.where(y_train == 1.0, torch.tensor(pos_weight), torch.tensor(1.0))

    model = GatedMLP(input_dim=8, hidden_dim=32)
    criterion = nn.BCELoss(weight=sample_weights)
    optimizer = optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)

    model.train()
    for _ in range(epochs):
        optimizer.zero_grad()
        preds = model(X_train)
        loss = criterion(preds, y_train)
        loss.backward()
        optimizer.step()

    model.eval()
    return model
