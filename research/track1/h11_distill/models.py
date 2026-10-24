"""Student model architectures: Static Head, Exemplar Retrieval, and Incremental Head."""
from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional, Sequence, Tuple
import torch
import torch.nn as nn
import torch.optim as optim

from .dataset import ALL_CANDIDATES


CLASS_NAMES: List[str] = [c.id for c in ALL_CANDIDATES] + ["unknown_candidate"]
CLASS_TO_IDX: Dict[str, int] = {name: i for i, name in enumerate(CLASS_NAMES)}
IDX_TO_CLASS: Dict[int, str] = {i: name for i, name in enumerate(CLASS_NAMES)}
NUM_CLASSES = len(CLASS_NAMES)


class FastFeatureEncoder:
    """Provides 256-dimensional embeddings with an LRU cache to avoid redundant model passes."""

    def __init__(self, use_real_model: bool = True, device: str = "cpu") -> None:
        self.use_real_model = use_real_model
        self.dim = 256
        self._real_embedder = None
        self._cache: Dict[str, List[float]] = {}
        if use_real_model:
            try:
                import sys
                from pathlib import Path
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


class BaseClassifierHead(nn.Module):
    """2-layer MLP classification head over frozen embeddings."""

    def __init__(self, in_features: int = 256, hidden_dim: int = 128, num_classes: int = NUM_CLASSES) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class PredictionResult:
    def __init__(self, selected_id: str, confidence: float, probabilities: Dict[str, float], source: str) -> None:
        self.selected_id = selected_id
        self.confidence = confidence
        self.probabilities = probabilities
        self.source = source


class StaticSmallHead:
    """Trained strictly on base initial dataset; never adapts during streaming."""

    def __init__(self, encoder: FastFeatureEncoder) -> None:
        self.encoder = encoder
        self.head = BaseClassifierHead()
        self.is_trained = False

    def fit_base(self, train_data: List[Tuple[str, str]], epochs: int = 30, lr: float = 0.01) -> None:
        if not train_data:
            return
        texts = [q for q, _ in train_data]
        targets = [CLASS_TO_IDX.get(c, CLASS_TO_IDX["unknown_candidate"]) for _, c in train_data]
        x = self.encoder.embed(texts)
        y = torch.tensor(targets, dtype=torch.long)

        optimizer = optim.AdamW(self.head.parameters(), lr=lr, weight_decay=1e-4)
        criterion = nn.CrossEntropyLoss()

        self.head.train()
        for _ in range(epochs):
            optimizer.zero_grad()
            logits = self.head(x)
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()

        self.head.eval()
        self.is_trained = True

    def predict(self, query: str, tenant_id: str = "tenant_retail") -> PredictionResult:
        with torch.no_grad():
            x = self.encoder.embed([query])
            logits = self.head(x)[0]
            probs = torch.softmax(logits, dim=-1).cpu().tolist()

        prob_map = {IDX_TO_CLASS[i]: probs[i] for i in range(NUM_CLASSES)}
        best_idx = int(torch.argmax(logits).item())
        best_id = IDX_TO_CLASS[best_idx]
        conf = probs[best_idx]
        return PredictionResult(best_id, conf, prob_map, "static_head")


class ExemplarRetrievalBaseline:
    """Retains a static base head, but augments decisions via k-NN memory of verified escalations."""

    def __init__(self, encoder: FastFeatureEncoder, similarity_threshold: float = 0.80) -> None:
        self.encoder = encoder
        self.static_head = StaticSmallHead(encoder)
        self.similarity_threshold = similarity_threshold
        # Memory buffer: (embedding, class_id, tenant_id)
        self.memory: List[Tuple[torch.Tensor, str, str]] = []

    def fit_base(self, train_data: List[Tuple[str, str]]) -> None:
        self.static_head.fit_base(train_data)

    def add_exemplar(self, query: str, action_id: str, tenant_id: str = "tenant_retail") -> None:
        with torch.no_grad():
            emb = self.encoder.embed([query])[0]
            emb = emb / (torch.norm(emb, p=2) + 1e-8)
        self.memory.append((emb, action_id, tenant_id))

    def predict(self, query: str, tenant_id: str = "tenant_retail", enforce_tenant_isolation: bool = True) -> PredictionResult:
        with torch.no_grad():
            query_emb = self.encoder.embed([query])[0]
            query_emb = query_emb / (torch.norm(query_emb, p=2) + 1e-8)

        # Filter memory by tenant if isolated
        candidate_memory = self.memory
        if enforce_tenant_isolation:
            candidate_memory = [m for m in self.memory if m[2] == tenant_id]

        if candidate_memory:
            similarities = []
            for mem_emb, act_id, _ in candidate_memory:
                sim = float(torch.dot(query_emb, mem_emb).item())
                similarities.append((sim, act_id))

            similarities.sort(key=lambda t: t[0], reverse=True)
            top_sim, top_act = similarities[0]

            if top_sim >= self.similarity_threshold:
                prob_map = {c: (0.95 if c == top_act else 0.05 / (NUM_CLASSES - 1)) for c in CLASS_NAMES}
                return PredictionResult(top_act, top_sim, prob_map, "exemplar_retrieval")

        # Fallback to static base head
        return self.static_head.predict(query, tenant_id)


class IncrementalSmallHead:
    """Online adapted head trained on verified escalations with an experience replay buffer."""

    def __init__(self, encoder: FastFeatureEncoder, buffer_size: int = 128) -> None:
        self.encoder = encoder
        self.head = BaseClassifierHead()
        self.replay_buffer: List[Tuple[str, str, str]] = []  # (query, action_id, tenant_id)
        self.buffer_size = buffer_size
        self.optimizer: Optional[optim.Optimizer] = None
        self.criterion = nn.CrossEntropyLoss()

    def fit_base(self, train_data: List[Tuple[str, str]], epochs: int = 30, lr: float = 0.01) -> None:
        for q, c in train_data:
            self.replay_buffer.append((q, c, "base"))

        texts = [q for q, _ in train_data]
        targets = [CLASS_TO_IDX.get(c, CLASS_TO_IDX["unknown_candidate"]) for _, c in train_data]
        x = self.encoder.embed(texts)
        y = torch.tensor(targets, dtype=torch.long)

        self.optimizer = optim.AdamW(self.head.parameters(), lr=lr, weight_decay=1e-4)

        self.head.train()
        for _ in range(epochs):
            self.optimizer.zero_grad()
            loss = self.criterion(self.head(x), y)
            loss.backward()
            self.optimizer.step()

        self.head.eval()

    def adapt_online(self, batch: List[Tuple[str, str, str]], steps: int = 25, lr: float = 0.02) -> None:
        """Incrementally updates weights on a batch of verified escalations, blended with replay."""
        if not batch:
            return

        # Add new instances to replay buffer
        for item in batch:
            self.replay_buffer.append(item)
            if len(self.replay_buffer) > self.buffer_size:
                # Retain random sample from buffer
                self.replay_buffer.pop(random.randint(0, len(self.replay_buffer) - 1))

        # Sample combined batch (50% new items, 50% replay memory)
        replay_sample = random.sample(self.replay_buffer, min(len(self.replay_buffer), len(batch)))
        training_items = list(batch) + list(replay_sample)

        texts = [q for q, _, _ in training_items]
        targets = [CLASS_TO_IDX.get(c, CLASS_TO_IDX["unknown_candidate"]) for _, c, _ in training_items]

        x = self.encoder.embed(texts)
        y = torch.tensor(targets, dtype=torch.long)

        opt = optim.AdamW(self.head.parameters(), lr=lr, weight_decay=1e-4)
        self.head.train()
        for _ in range(steps):
            opt.zero_grad()
            loss = self.criterion(self.head(x), y)
            loss.backward()
            opt.step()
        self.head.eval()

    def predict(self, query: str, tenant_id: str = "tenant_retail") -> PredictionResult:
        with torch.no_grad():
            x = self.encoder.embed([query])
            logits = self.head(x)[0]
            probs = torch.softmax(logits, dim=-1).cpu().tolist()

        prob_map = {IDX_TO_CLASS[i]: probs[i] for i in range(NUM_CLASSES)}
        best_idx = int(torch.argmax(logits).item())
        best_id = IDX_TO_CLASS[best_idx]
        conf = probs[best_idx]
        return PredictionResult(best_id, conf, prob_map, "incremental_head")
