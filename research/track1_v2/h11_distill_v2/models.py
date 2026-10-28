"""Model architectures, feature encoders, and selective prediction for H11 v2."""
from __future__ import annotations

import math
from pathlib import Path
import random
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple
import torch
import torch.nn as nn
import torch.optim as optim

from .dataset import ALL_CANDIDATES


CLASS_NAMES: List[str] = [c.id for c in ALL_CANDIDATES] + ["unknown_candidate"]
CLASS_TO_IDX: Dict[str, int] = {name: i for i, name in enumerate(CLASS_NAMES)}
IDX_TO_CLASS: Dict[int, str] = {i: name for i, name in enumerate(CLASS_NAMES)}
NUM_CLASSES = len(CLASS_NAMES)

TENANT_NAMES = ["tenant_retail", "tenant_logistics"]
TENANT_TO_IDX = {t: i for i, t in enumerate(TENANT_NAMES)}


class FastFeatureEncoder:
    """Provides 256-dimensional embeddings with an LRU cache."""

    def __init__(self, use_real_model: bool = True, device: str = "cpu") -> None:
        self.use_real_model = use_real_model
        self.dim = 256
        self._real_embedder = None
        self._cache: Dict[str, List[float]] = {}
        if use_real_model:
            try:
                repo_src = Path(__file__).resolve().parents[3] / "src"
                if str(repo_src) not in sys.path:
                    sys.path.insert(0, str(repo_src))
                from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
                self._real_embedder = EmbeddingGemma2Embeddings(
                    dimensions=self.dim,
                    device=device,
                    local_files_only=True,
                )
            except Exception:
                self.use_real_model = False

    def embed(self, texts: Sequence[str]) -> torch.Tensor:
        missing = [t for t in texts if t not in self._cache]
        if missing:
            if self.use_real_model and self._real_embedder is not None:
                vectors = self._real_embedder.embed(missing, role="QUERY")
                for t, v in zip(missing, vectors):
                    self._cache[t] = v
            else:
                for text in missing:
                    words = text.lower().split()
                    vec = [0.0] * self.dim
                    for word in words:
                        h = hash(word)
                        idx1 = abs(h) % self.dim
                        idx2 = abs(h >> 8) % self.dim
                        sign1 = 1.0 if (h & 1) else -1.0
                        sign2 = 1.0 if (h & 2) else -1.0
                        vec[idx1] += sign1
                        vec[idx2] += sign2
                    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
                    self._cache[text] = [v / norm for v in vec]

        return torch.tensor([self._cache[t] for t in texts], dtype=torch.float32)

    def embed_with_tenant(self, texts: Sequence[str], tenants: Sequence[str]) -> torch.Tensor:
        """Appends one-hot tenant indicator to embedding: 256 + 2 = 258 dims."""
        base_embs = self.embed(texts)
        tenant_vectors = []
        for t in tenants:
            t_idx = TENANT_TO_IDX.get(t, 0)
            vec = [0.0] * len(TENANT_NAMES)
            vec[t_idx] = 1.0
            tenant_vectors.append(vec)
        tenant_tensor = torch.tensor(tenant_vectors, dtype=torch.float32)
        return torch.cat([base_embs, tenant_tensor], dim=-1)


class BaseClassifierHead(nn.Module):
    """2-layer MLP classification head over tenant-conditioned embeddings (258 dims)."""

    def __init__(self, in_features: int = 258, hidden_dim: int = 128, num_classes: int = NUM_CLASSES) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class SelectivePrediction:
    def __init__(
        self,
        selected_id: str,
        confidence: float,
        margin: float,
        autonomous_accepted: bool,
        probabilities: Dict[str, float],
        source: str,
    ) -> None:
        self.selected_id = selected_id
        self.confidence = confidence
        self.margin = margin
        self.autonomous_accepted = autonomous_accepted
        self.probabilities = probabilities
        self.source = source


class StaticSmallHead:
    """Trained strictly on initial base distribution; frozen parameters."""

    def __init__(self, encoder: FastFeatureEncoder, risk_threshold: float = 0.70) -> None:
        self.encoder = encoder
        self.head = BaseClassifierHead()
        self.risk_threshold = risk_threshold
        self.is_trained = False

    def fit_base(self, train_data: List[Tuple[str, str, str]], epochs: int = 25, lr: float = 0.01) -> None:
        if not train_data:
            return
        texts = [q for q, _, _ in train_data]
        tenants = [t for _, _, t in train_data]
        targets = [CLASS_TO_IDX.get(c, CLASS_TO_IDX["unknown_candidate"]) for _, c, _ in train_data]

        x = self.encoder.embed_with_tenant(texts, tenants)
        y = torch.tensor(targets, dtype=torch.long)

        optimizer = optim.AdamW(self.head.parameters(), lr=lr, weight_decay=1e-4)
        criterion = nn.CrossEntropyLoss()

        self.head.train()
        for _ in range(epochs):
            optimizer.zero_grad()
            loss = criterion(self.head(x), y)
            loss.backward()
            optimizer.step()

        self.head.eval()
        self.is_trained = True

    def predict(self, query: str, tenant_id: str = "tenant_retail") -> SelectivePrediction:
        with torch.no_grad():
            x = self.encoder.embed_with_tenant([query], [tenant_id])
            logits = self.head(x)[0]
            probs = torch.softmax(logits, dim=-1).cpu().tolist()

        prob_map = {IDX_TO_CLASS[i]: probs[i] for i in range(NUM_CLASSES)}
        sorted_indices = sorted(range(NUM_CLASSES), key=lambda i: probs[i], reverse=True)
        top1_idx = sorted_indices[0]
        top2_idx = sorted_indices[1]

        best_id = IDX_TO_CLASS[top1_idx]
        conf = probs[top1_idx]
        margin = probs[top1_idx] - probs[top2_idx]
        accepted = (conf >= self.risk_threshold)

        return SelectivePrediction(best_id, conf, margin, accepted, prob_map, "static_head")


class TenantScopedKNN:
    """Non-parametric k-NN retrieval memory with hard tenant isolation."""

    def __init__(self, encoder: FastFeatureEncoder, similarity_threshold: float = 0.80) -> None:
        self.encoder = encoder
        self.static_head = StaticSmallHead(encoder)
        self.similarity_threshold = similarity_threshold
        # Partitioned memory: tenant_id -> list of (normalized_emb, action_id, query)
        self.tenant_memory: Dict[str, List[Tuple[torch.Tensor, str, str]]] = {
            "tenant_retail": [],
            "tenant_logistics": [],
        }

    def fit_base(self, train_data: List[Tuple[str, str, str]]) -> None:
        self.static_head.fit_base(train_data)

    def add_exemplar(self, query: str, action_id: str, tenant_id: str) -> None:
        with torch.no_grad():
            emb = self.encoder.embed([query])[0]
            emb = emb / (torch.norm(emb, p=2) + 1e-8)
        if tenant_id not in self.tenant_memory:
            self.tenant_memory[tenant_id] = []
        self.tenant_memory[tenant_id].append((emb, action_id, query))

    def predict(self, query: str, tenant_id: str = "tenant_retail") -> SelectivePrediction:
        with torch.no_grad():
            query_emb = self.encoder.embed([query])[0]
            query_emb = query_emb / (torch.norm(query_emb, p=2) + 1e-8)

        # Retrieve strictly from target tenant partition (Hard Namespace Policy)
        partition = self.tenant_memory.get(tenant_id, [])
        if partition:
            sims = [(float(torch.dot(query_emb, mem_emb).item()), act_id) for mem_emb, act_id, _ in partition]
            sims.sort(key=lambda x: x[0], reverse=True)
            top_sim, top_act = sims[0]
            margin = top_sim - (sims[1][0] if len(sims) > 1 else 0.0)

            if top_sim >= self.similarity_threshold:
                prob_map = {c: (0.98 if c == top_act else 0.02 / (NUM_CLASSES - 1)) for c in CLASS_NAMES}
                accepted = True
                return SelectivePrediction(top_act, top_sim, margin, accepted, prob_map, "tenant_scoped_knn")

        # Fallback to static base head if no exemplar matches above threshold
        return self.static_head.predict(query, tenant_id)


class IncrementalSmallHead:
    """Online adapted head with experience replay and tenant conditioning."""

    def __init__(
        self,
        encoder: FastFeatureEncoder,
        use_replay: bool = True,
        buffer_size: int = 128,
        risk_threshold: float = 0.70,
    ) -> None:
        self.encoder = encoder
        self.use_replay = use_replay
        self.buffer_size = buffer_size
        self.risk_threshold = risk_threshold
        self.head = BaseClassifierHead()
        self.replay_buffer: List[Tuple[str, str, str]] = []  # (query, action_id, tenant_id)
        self.criterion = nn.CrossEntropyLoss()

    def fit_base(self, train_data: List[Tuple[str, str, str]], epochs: int = 25, lr: float = 0.01) -> None:
        if self.use_replay:
            for item in train_data:
                self.replay_buffer.append(item)

        texts = [q for q, _, _ in train_data]
        tenants = [t for _, _, t in train_data]
        targets = [CLASS_TO_IDX.get(c, CLASS_TO_IDX["unknown_candidate"]) for _, c, _ in train_data]

        x = self.encoder.embed_with_tenant(texts, tenants)
        y = torch.tensor(targets, dtype=torch.long)

        optimizer = optim.AdamW(self.head.parameters(), lr=lr, weight_decay=1e-4)

        self.head.train()
        for _ in range(epochs):
            optimizer.zero_grad()
            loss = self.criterion(self.head(x), y)
            loss.backward()
            optimizer.step()

        self.head.eval()

    def update_online(self, new_items: List[Tuple[str, str, str]], steps: int = 15, lr: float = 0.015) -> None:
        """Online gradient update on new items, blended with replay memory if enabled."""
        if not new_items:
            return

        if self.use_replay:
            for item in new_items:
                self.replay_buffer.append(item)
                if len(self.replay_buffer) > self.buffer_size:
                    self.replay_buffer.pop(random.randint(0, len(self.replay_buffer) - 1))

            replay_sample = random.sample(self.replay_buffer, min(len(self.replay_buffer), len(new_items) * 2))
            training_batch = list(new_items) + list(replay_sample)
        else:
            # Ablation arm: NO replay (susceptible to catastrophic forgetting)
            training_batch = list(new_items)

        texts = [q for q, _, _ in training_batch]
        tenants = [t for _, _, t in training_batch]
        targets = [CLASS_TO_IDX.get(c, CLASS_TO_IDX["unknown_candidate"]) for _, c, _ in training_batch]

        x = self.encoder.embed_with_tenant(texts, tenants)
        y = torch.tensor(targets, dtype=torch.long)

        opt = optim.AdamW(self.head.parameters(), lr=lr, weight_decay=1e-4)
        self.head.train()
        for _ in range(steps):
            opt.zero_grad()
            loss = self.criterion(self.head(x), y)
            loss.backward()
            opt.step()
        self.head.eval()

    def predict(self, query: str, tenant_id: str = "tenant_retail") -> SelectivePrediction:
        with torch.no_grad():
            x = self.encoder.embed_with_tenant([query], [tenant_id])
            logits = self.head(x)[0]
            probs = torch.softmax(logits, dim=-1).cpu().tolist()

        prob_map = {IDX_TO_CLASS[i]: probs[i] for i in range(NUM_CLASSES)}
        sorted_indices = sorted(range(NUM_CLASSES), key=lambda i: probs[i], reverse=True)
        top1_idx = sorted_indices[0]
        top2_idx = sorted_indices[1]

        best_id = IDX_TO_CLASS[top1_idx]
        conf = probs[top1_idx]
        margin = probs[top1_idx] - probs[top2_idx]
        accepted = (conf >= self.risk_threshold)

        return SelectivePrediction(best_id, conf, margin, accepted, prob_map, "incremental_head")
