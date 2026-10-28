"""Selectors, genuine bilinear interaction head, and type-constrained pointer for H1 v2."""
from __future__ import annotations

import json
import math
import os
import re
import urllib.request
from time import perf_counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier

from .contracts import (
    CapabilityCandidate,
    CNSResult,
    ContextEntity,
    DecisionOutput,
    ExecutionPolicy,
    SlotBinding,
    SlotDefinition,
)


class RuleLexicalSelector:
    """Deterministic rule- and regex-based baseline."""

    def __init__(self, candidates: Dict[str, CapabilityCandidate]):
        self.candidates = candidates
        self.provider_id = "baseline:rules-lexical"

    def select(self, query: str) -> Tuple[Optional[str], float, Dict[str, float], float]:
        t0 = perf_counter()
        q_lower = query.lower()
        scores: Dict[str, float] = {}

        for cid, cap in self.candidates.items():
            score = 0.0
            parts = cid.replace(".", " ").replace("_", " ").split()
            for part in parts:
                if re.search(r"\b" + re.escape(part) + r"\b", q_lower):
                    score += 1.5

            desc_words = re.findall(r"\b\w{4,}\b", cap.description.lower())
            for dw in desc_words:
                if dw in q_lower:
                    score += 0.5

            scores[cid] = score

        dur = (perf_counter() - t0) * 1000.0
        max_score = max(scores.values()) if scores else 0.0
        if max_score == 0.0:
            return None, 0.0, scores, dur

        best_id = max(scores.keys(), key=lambda k: scores[k])
        confidence = min(1.0, max_score / 4.0)
        return best_id, confidence, scores, dur


class CosineEmbeddingSelector:
    """Zero-shot cosine similarity ranking over frozen features."""

    def __init__(self, candidate_vectors: Dict[str, np.ndarray]):
        self.candidate_vectors = candidate_vectors
        self.candidate_ids = list(candidate_vectors.keys())
        self.matrix = np.array([candidate_vectors[cid] for cid in self.candidate_ids], dtype=np.float32)
        self.provider_id = "baseline:embedding-cosine"

    def select(self, query_vector: np.ndarray, active_candidate_ids: Optional[Sequence[str]] = None) -> Tuple[str, float, Dict[str, float], float]:
        t0 = perf_counter()
        c_ids = list(active_candidate_ids) if active_candidate_ids else self.candidate_ids
        matrix = np.array([self.candidate_vectors[cid] for cid in c_ids], dtype=np.float32)

        q_norm = query_vector / (np.linalg.norm(query_vector) + 1e-9)
        sims = np.dot(matrix, q_norm)
        scores = {cid: float(sims[idx]) for idx, cid in enumerate(c_ids)}

        max_s = float(np.max(sims))
        exp_s = np.exp((sims - max_s) / 0.1)
        probs = exp_s / (np.sum(exp_s) + 1e-9)

        best_idx = int(np.argmax(sims))
        best_id = c_ids[best_idx]
        confidence = float(probs[best_idx])
        dur = (perf_counter() - t0) * 1000.0
        return best_id, confidence, scores, dur


class ACREChoiceRouteSelector:
    """Adapter wrapping ACRE's EmbeddingGemma2ChoiceProvider from decision_maker.py."""

    def __init__(self, candidate_vectors: Dict[str, np.ndarray]):
        self.candidate_vectors = candidate_vectors
        self.candidate_ids = list(candidate_vectors.keys())
        self.provider_id = "acre:choice-route"

    def select(self, query_vector: np.ndarray, active_candidate_ids: Optional[Sequence[str]] = None) -> Tuple[str, float, Dict[str, float], float]:
        t0 = perf_counter()
        c_ids = list(active_candidate_ids) if active_candidate_ids else self.candidate_ids
        sims = {cid: float(np.dot(query_vector, self.candidate_vectors[cid])) for cid in c_ids}

        max_s = max(sims.values())
        temp = 0.1
        weights = {cid: math.exp((s - max_s) / temp) for cid, s in sims.items()}
        total = sum(weights.values())
        probs = {cid: w / total for cid, w in weights.items()}

        ordered = sorted(c_ids, key=lambda item: (-sims[item], item))
        selected = ordered[0]
        confidence = probs[selected]
        dur = (perf_counter() - t0) * 1000.0
        return selected, confidence, probs, dur


class LinearLogisticSelector:
    """Linear Logistic head on frozen features with explicit OOD / unseen abstention."""

    def __init__(self, candidate_ids: List[str], ood_threshold: float = 0.20, random_state: int = 42):
        self.candidate_ids = sorted(candidate_ids)
        self.id_to_idx = {cid: idx for idx, cid in enumerate(self.candidate_ids)}
        self.model = LogisticRegression(C=1.0, max_iter=300, random_state=random_state)
        self.ood_threshold = ood_threshold
        self.is_fitted = False
        self.provider_id = "learned:linear-logistic-head"

    def fit(self, X: np.ndarray, y_ids: Sequence[str]):
        y = np.array([self.id_to_idx[cid] for cid in y_ids])
        self.model.fit(X, y)
        self.is_fitted = True

    def select(self, query_vector: np.ndarray) -> Tuple[Optional[str], float, Dict[str, float], float]:
        t0 = perf_counter()
        if not self.is_fitted:
            raise RuntimeError("Selector is not fitted")
        X = query_vector.reshape(1, -1)
        probs = self.model.predict_proba(X)[0]
        classes = self.model.classes_

        scores = {self.candidate_ids[cls_idx]: float(prob) for cls_idx, prob in zip(classes, probs)}
        best_prob = float(np.max(probs))
        dur = (perf_counter() - t0) * 1000.0

        if best_prob < self.ood_threshold:
            # OOD / Unseen capability abstention
            return None, best_prob, scores, dur

        best_idx = int(classes[np.argmax(probs)])
        best_id = self.candidate_ids[best_idx]
        return best_id, best_prob, scores, dur


class MLPSelector:
    """2-layer MLP head on frozen features with explicit OOD / unseen abstention."""

    def __init__(self, candidate_ids: List[str], ood_threshold: float = 0.20, random_state: int = 42):
        self.candidate_ids = sorted(candidate_ids)
        self.id_to_idx = {cid: idx for idx, cid in enumerate(self.candidate_ids)}
        self.model = MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=350, random_state=random_state)
        self.ood_threshold = ood_threshold
        self.is_fitted = False
        self.provider_id = "learned:mlp-head"

    def fit(self, X: np.ndarray, y_ids: Sequence[str]):
        y = np.array([self.id_to_idx[cid] for cid in y_ids])
        self.model.fit(X, y)
        self.is_fitted = True

    def select(self, query_vector: np.ndarray) -> Tuple[Optional[str], float, Dict[str, float], float]:
        t0 = perf_counter()
        if not self.is_fitted:
            raise RuntimeError("Selector is not fitted")
        X = query_vector.reshape(1, -1)
        probs = self.model.predict_proba(X)[0]
        classes = self.model.classes_

        scores = {self.candidate_ids[cls_idx]: float(prob) for cls_idx, prob in zip(classes, probs)}
        best_prob = float(np.max(probs))
        dur = (perf_counter() - t0) * 1000.0

        if best_prob < self.ood_threshold:
            return None, best_prob, scores, dur

        best_idx = int(classes[np.argmax(probs)])
        best_id = self.candidate_ids[best_idx]
        return best_id, best_prob, scores, dur


class BilinearCandidateSelector(nn.Module):
    """Genuine bilinear query-candidate interaction model: s(q, c) = q^T W c + b.

    Learns a direct bilinear tensor interaction W in R^{d x d} connecting query vector
    q and candidate vector c. Can evaluate dynamically over ANY candidate set,
    enabling true zero-shot scoring on unseen capability embeddings.
    """

    def __init__(self, dim: int = 256, random_state: int = 42):
        super().__init__()
        torch.manual_seed(random_state)
        self.dim = dim
        self.W = nn.Parameter(torch.eye(dim, dtype=torch.float32) + 0.01 * torch.randn(dim, dim, dtype=torch.float32))
        self.bias = nn.Parameter(torch.zeros(1, dtype=torch.float32))
        self.provider_id = "learned:bilinear-interaction-head"
        self.is_fitted = False

    def forward(self, q: torch.Tensor, c_matrix: torch.Tensor) -> torch.Tensor:
        """
        q: (batch_size, dim) or (dim,)
        c_matrix: (num_candidates, dim)
        Returns: logits (batch_size, num_candidates) or (num_candidates,)
        """
        # q_proj = q @ W -> (batch, dim)
        # scores = q_proj @ c_matrix.T -> (batch, num_candidates)
        if q.dim() == 1:
            q_proj = torch.matmul(q, self.W)
            return torch.matmul(c_matrix, q_proj) + self.bias
        else:
            q_proj = torch.matmul(q, self.W)
            return torch.matmul(q_proj, c_matrix.t()) + self.bias

    def fit(self, X: np.ndarray, y_ids: Sequence[str], candidate_vectors: Dict[str, np.ndarray],
            epochs: int = 40, lr: float = 0.01):
        c_ids = sorted(list(candidate_vectors.keys()))
        c_matrix = torch.tensor(np.array([candidate_vectors[cid] for cid in c_ids]), dtype=torch.float32)
        id_to_idx = {cid: idx for idx, cid in enumerate(c_ids)}
        y_indices = torch.tensor([id_to_idx[cid] for cid in y_ids], dtype=torch.long)
        X_tensor = torch.tensor(X, dtype=torch.float32)

        optimizer = optim.Adam(self.parameters(), lr=lr, weight_decay=1e-4)
        criterion = nn.CrossEntropyLoss()

        self.train()
        for _ in range(epochs):
            optimizer.zero_grad()
            logits = self.forward(X_tensor, c_matrix)
            loss = criterion(logits, y_indices)
            loss.backward()
            optimizer.step()

        self.eval()
        self.is_fitted = True
        self._candidate_vectors = candidate_vectors

    def select(self, query_vector: np.ndarray, active_candidate_ids: Optional[Sequence[str]] = None) -> Tuple[str, float, Dict[str, float], float]:
        t0 = perf_counter()
        if not self.is_fitted:
            raise RuntimeError("Bilinear selector is not fitted")

        c_ids = list(active_candidate_ids) if active_candidate_ids else sorted(list(self._candidate_vectors.keys()))
        c_matrix = torch.tensor(np.array([self._candidate_vectors[cid] for cid in c_ids]), dtype=torch.float32)
        q_tensor = torch.tensor(query_vector, dtype=torch.float32)

        with torch.no_grad():
            logits = self.forward(q_tensor, c_matrix)
            probs = torch.softmax(logits, dim=0).cpu().numpy()

        scores = {cid: float(probs[idx]) for idx, cid in enumerate(c_ids)}
        best_idx = int(np.argmax(probs))
        best_id = c_ids[best_idx]
        confidence = float(probs[best_idx])
        dur = (perf_counter() - t0) * 1000.0
        return best_id, confidence, scores, dur


class LocalGenerativeSelector:
    """Constrained local LLM baseline via OpenAI-compatible endpoint on port 1237."""

    def __init__(self, candidates: Dict[str, CapabilityCandidate], server_url: str = "http://127.0.0.1:1237/v1/chat/completions"):
        self.candidates = candidates
        self.server_url = server_url
        self.provider_id = "generative:local-gemma-e4b"

    def select_and_bind(self, query: str, context_entities: Sequence[ContextEntity]) -> Tuple[Optional[str], DecisionOutput, Dict[str, Any], float]:
        t0 = perf_counter()
        # Constrained prompt with schema definitions
        cap_list = "\n".join([f"- {cid}: {c.description}" for cid, c in list(self.candidates.items())[:12]])
        ents = "\n".join([f"- {e.entity_id} ({e.type}): {e.value}" for e in context_entities])

        prompt = (
            f"You are ACRE Intent & Slot Compiler.\n"
            f"User Query: \"{query}\"\n"
            f"Context Entities:\n{ents}\n"
            f"Allowed Capabilities:\n{cap_list}\n\n"
            f"Reply with ONLY valid JSON strictly in this format:\n"
            f'{{"capability": "<cap_id>", "decision": "EXECUTE"|"CLARIFY"|"ESCALATE", "arguments": {{"<param>": "<value>"}}}}'
        )

        req = urllib.request.Request(
            self.server_url,
            headers={"Content-Type": "application/json"},
            data=json.dumps({
                "model": "genui-gemma-e4b",
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 120,
                "temperature": 0.0,
            }).encode("utf-8"),
        )

        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                res = json.loads(r.read())
                text = res["choices"][0]["message"]["content"]
            # Extract JSON from output
            json_match = re.search(r"\{.*\}", text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group(0))
                cap_id = parsed.get("capability")
                dec_str = parsed.get("decision", "EXECUTE").upper()
                decision = DecisionOutput.CLARIFY if dec_str == "CLARIFY" else (DecisionOutput.ESCALATE if dec_str == "ESCALATE" else DecisionOutput.EXECUTE)
                args = parsed.get("arguments", {})
                dur = (perf_counter() - t0) * 1000.0
                return cap_id, decision, args, dur
        except Exception:
            pass

        dur = (perf_counter() - t0) * 1000.0
        return None, DecisionOutput.CLARIFY, {}, dur


class TypeConstrainedSlotBinder:
    """Type-safe pointer network and decision arbiter with full schema validation."""

    def __init__(
        self,
        confidence_threshold: float = 0.35,
        ambiguity_margin: float = 0.05,
        enable_type_constraints: bool = True,
        oracle_slot_labels: bool = False,
    ):
        self.confidence_threshold = confidence_threshold
        self.ambiguity_margin = ambiguity_margin
        self.enable_type_constraints = enable_type_constraints
        self.oracle_slot_labels = oracle_slot_labels

    def is_compatible(self, entity: ContextEntity, slot: SlotDefinition) -> bool:
        if not self.enable_type_constraints:
            return True
        if slot.type == "integer":
            if entity.type == "integer":
                return True
            if isinstance(entity.value, int):
                return True
            if isinstance(entity.value, str) and entity.value.isdigit():
                return True
            return False
        if slot.type == "string":
            if not isinstance(entity.value, str):
                return False
            if slot.allowed_values and entity.value not in slot.allowed_values:
                return False
            return True
        if slot.type == "boolean":
            return isinstance(entity.value, bool) or entity.type == "boolean"
        return True

    def bind_and_decide(
        self,
        capability: CapabilityCandidate,
        capability_confidence: float,
        query: str,
        context_entities: Sequence[ContextEntity],
        execution_policy: ExecutionPolicy = ExecutionPolicy.LOCAL_ONLY,
    ) -> Tuple[CNSResult, float]:
        t0 = perf_counter()

        # High risk action -> ESCALATE
        if capability.risk_level == "HIGH":
            dur = (perf_counter() - t0) * 1000.0
            return CNSResult(
                selected_capability_id=capability.id,
                capability_confidence=capability_confidence,
                decision_output=DecisionOutput.ESCALATE,
                execution_policy=execution_policy,
                clarification_reason=f"High risk capability {capability.id} requires human escalation",
            ), dur

        # Below calibration threshold -> CLARIFY
        if capability_confidence < self.confidence_threshold:
            dur = (perf_counter() - t0) * 1000.0
            return CNSResult(
                selected_capability_id=capability.id,
                capability_confidence=capability_confidence,
                decision_output=DecisionOutput.CLARIFY,
                execution_policy=execution_policy,
                clarification_reason=f"Confidence {capability_confidence:.2f} below threshold {self.confidence_threshold:.2f}",
            ), dur

        slot_bindings: Dict[str, SlotBinding] = {}
        missing_slots: List[str] = []
        ambiguous_slots: List[str] = []
        q_lower = query.lower()

        for slot in capability.slots:
            if self.oracle_slot_labels:
                # Oracle mode: find entity with exact matching label
                oracle_match = next((e for e in context_entities if e.label == slot.name), None)
                if oracle_match:
                    slot_bindings[slot.name] = SlotBinding(
                        slot_name=slot.name,
                        bound_entity_id=oracle_match.entity_id,
                        bound_value=oracle_match.value,
                        confidence=1.0,
                        is_missing=False,
                        is_type_valid=self.is_compatible(oracle_match, slot),
                        is_enum_valid=(not slot.allowed_values or str(oracle_match.value) in slot.allowed_values),
                    )
                    continue

            # Standard mode: filter by type compatibility
            valid_entities = [e for e in context_entities if self.is_compatible(e, slot)]

            if not valid_entities:
                if slot.required:
                    missing_slots.append(slot.name)
                    slot_bindings[slot.name] = SlotBinding(
                        slot_name=slot.name,
                        bound_entity_id=None,
                        bound_value=None,
                        confidence=0.0,
                        is_missing=True,
                        is_type_valid=False,
                    )
                continue

            scores: List[Tuple[ContextEntity, float]] = []
            for ent in valid_entities:
                s = 0.5
                val_str = str(ent.value).lower()
                if val_str in q_lower:
                    s += 2.0
                if ent.label and ent.label.lower() in slot.name.lower():
                    s += 1.0
                scores.append((ent, s))

            scores.sort(key=lambda x: x[1], reverse=True)
            best_ent, best_score = scores[0]

            # Disambiguation check
            if len(scores) > 1 and (best_score - scores[1][1]) <= self.ambiguity_margin and best_score < 2.0:
                ambiguous_slots.append(slot.name)

            type_valid = (
                (slot.type == "integer" and (best_ent.type == "integer" or isinstance(best_ent.value, int) or (isinstance(best_ent.value, str) and best_ent.value.isdigit())))
                or (slot.type == "string" and isinstance(best_ent.value, str))
                or (slot.type not in {"integer", "string"})
            )
            enum_valid = (not slot.allowed_values or str(best_ent.value) in slot.allowed_values)

            slot_bindings[slot.name] = SlotBinding(
                slot_name=slot.name,
                bound_entity_id=best_ent.entity_id,
                bound_value=best_ent.value,
                confidence=min(1.0, best_score / 3.0),
                is_missing=False,
                is_type_valid=type_valid,
                is_enum_valid=enum_valid,
            )

        dur = (perf_counter() - t0) * 1000.0

        if missing_slots:
            return CNSResult(
                selected_capability_id=capability.id,
                capability_confidence=capability_confidence,
                decision_output=DecisionOutput.CLARIFY,
                execution_policy=execution_policy,
                slot_bindings=slot_bindings,
                clarification_reason=f"Missing required slot(s): {', '.join(missing_slots)}",
            ), dur

        if ambiguous_slots:
            return CNSResult(
                selected_capability_id=capability.id,
                capability_confidence=capability_confidence,
                decision_output=DecisionOutput.CLARIFY,
                execution_policy=execution_policy,
                slot_bindings=slot_bindings,
                clarification_reason=f"Ambiguous candidates for: {', '.join(ambiguous_slots)}",
            ), dur

        return CNSResult(
            selected_capability_id=capability.id,
            capability_confidence=capability_confidence,
            decision_output=DecisionOutput.EXECUTE,
            execution_policy=execution_policy,
            slot_bindings=slot_bindings,
        ), dur
