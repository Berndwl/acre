"""Selectors, heads, and type-constrained pointer mechanism for H1 CNS Compiler."""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier

from .contracts import (
    CapabilityCandidate,
    CNSRequest,
    CNSResult,
    ContextEntity,
    DecisionOutput,
    ExecutionPolicy,
    SlotBinding,
    SlotDefinition,
)


class RuleLexicalSelector:
    """Deterministic rule- and keyword-based baseline."""

    def __init__(self, candidates: Dict[str, CapabilityCandidate]):
        self.candidates = candidates
        self.provider_id = "baseline:rules-lexical"

    def select(self, query: str) -> Tuple[Optional[str], float, Dict[str, float]]:
        q_lower = query.lower()
        scores: Dict[str, float] = {}

        for cid, cap in self.candidates.items():
            score = 0.0
            # Match capability id segments
            parts = cid.replace(".", " ").replace("_", " ").split()
            for part in parts:
                if re.search(r"\b" + re.escape(part) + r"\b", q_lower):
                    score += 1.5

            # Match description words
            desc_words = re.findall(r"\b\w{4,}\b", cap.description.lower())
            for dw in desc_words:
                if dw in q_lower:
                    score += 0.5

            scores[cid] = score

        max_score = max(scores.values()) if scores else 0.0
        if max_score == 0.0:
            return None, 0.0, scores

        best_id = max(scores.keys(), key=lambda k: scores[k])
        confidence = min(1.0, max_score / 4.0)
        return best_id, confidence, scores


class CosineEmbeddingSelector:
    """Zero-shot cosine similarity ranking over frozen features."""

    def __init__(self, candidate_vectors: Dict[str, np.ndarray]):
        self.candidate_vectors = candidate_vectors
        self.candidate_ids = list(candidate_vectors.keys())
        self.matrix = np.array([candidate_vectors[cid] for cid in self.candidate_ids], dtype=np.float32)
        self.provider_id = "baseline:embedding-cosine"

    def select(self, query_vector: np.ndarray) -> Tuple[str, float, Dict[str, float]]:
        q_norm = query_vector / (np.linalg.norm(query_vector) + 1e-9)
        sims = np.dot(self.matrix, q_norm)
        scores = {cid: float(sims[idx]) for idx, cid in enumerate(self.candidate_ids)}

        # Softmax normalized probabilities
        max_s = float(np.max(sims))
        exp_s = np.exp((sims - max_s) / 0.1)
        probs = exp_s / (np.sum(exp_s) + 1e-9)

        best_idx = int(np.argmax(sims))
        best_id = self.candidate_ids[best_idx]
        confidence = float(probs[best_idx])
        return best_id, confidence, scores


class LinearLogisticSelector:
    """Trained Logistic Regression head on top of frozen features."""

    def __init__(self, candidate_ids: List[str]):
        self.candidate_ids = sorted(candidate_ids)
        self.id_to_idx = {cid: idx for idx, cid in enumerate(self.candidate_ids)}
        self.model = LogisticRegression(C=1.0, max_iter=200, random_state=42)
        self.is_fitted = False
        self.provider_id = "learned:linear-logistic-head"

    def fit(self, X: np.ndarray, y_ids: Sequence[str]):
        y = np.array([self.id_to_idx[cid] for cid in y_ids])
        self.model.fit(X, y)
        self.is_fitted = True

    def select(self, query_vector: np.ndarray) -> Tuple[str, float, Dict[str, float]]:
        if not self.is_fitted:
            raise RuntimeError("LinearLogisticSelector has not been fitted")
        X = query_vector.reshape(1, -1)
        probs = self.model.predict_proba(X)[0]
        classes = self.model.classes_

        scores = {self.candidate_ids[cls_idx]: float(prob) for cls_idx, prob in zip(classes, probs)}
        best_idx = int(classes[np.argmax(probs)])
        best_id = self.candidate_ids[best_idx]
        confidence = float(np.max(probs))
        return best_id, confidence, scores


class MLPBilinearSelector:
    """Trained 2-layer MLP head on frozen features."""

    def __init__(self, candidate_ids: List[str]):
        self.candidate_ids = sorted(candidate_ids)
        self.id_to_idx = {cid: idx for idx, cid in enumerate(self.candidate_ids)}
        self.model = MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=250, random_state=42)
        self.is_fitted = False
        self.provider_id = "learned:mlp-head"

    def fit(self, X: np.ndarray, y_ids: Sequence[str]):
        y = np.array([self.id_to_idx[cid] for cid in y_ids])
        self.model.fit(X, y)
        self.is_fitted = True

    def select(self, query_vector: np.ndarray) -> Tuple[str, float, Dict[str, float]]:
        if not self.is_fitted:
            raise RuntimeError("MLPBilinearSelector has not been fitted")
        X = query_vector.reshape(1, -1)
        probs = self.model.predict_proba(X)[0]
        classes = self.model.classes_

        scores = {self.candidate_ids[cls_idx]: float(prob) for cls_idx, prob in zip(classes, probs)}
        best_idx = int(classes[np.argmax(probs)])
        best_id = self.candidate_ids[best_idx]
        confidence = float(np.max(probs))
        return best_id, confidence, scores


class TypeConstrainedSlotBinder:
    """Type-safe pointer network and decision arbiter.

    Binds slots only to type-compatible entities in context and determines
    whether to EXECUTE, CLARIFY, or ESCALATE.
    """

    def __init__(
        self,
        confidence_threshold: float = 0.40,
        ambiguity_margin: float = 0.05,
        enable_type_constraints: bool = True,
    ):
        self.confidence_threshold = confidence_threshold
        self.ambiguity_margin = ambiguity_margin
        self.enable_type_constraints = enable_type_constraints

    def is_compatible(self, entity: ContextEntity, slot: SlotDefinition) -> bool:
        if not self.enable_type_constraints:
            return True  # Ablation mode: ignore type compatibility
        if slot.type == "integer":
            if entity.type == "integer":
                return True
            if isinstance(entity.value, int):
                return True
            if isinstance(entity.value, str) and entity.value.isdigit():
                return True
            return False
        if slot.type == "string":
            return isinstance(entity.value, str)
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
    ) -> CNSResult:
        # Check high-risk / prohibited actions first -> ESCALATE
        if capability.risk_level == "HIGH":
            return CNSResult(
                selected_capability_id=capability.id,
                capability_confidence=capability_confidence,
                decision_output=DecisionOutput.ESCALATE,
                execution_policy=execution_policy,
                clarification_reason=f"Capability {capability.id} is marked HIGH risk, requires human escalation",
            )

        if capability_confidence < self.confidence_threshold:
            return CNSResult(
                selected_capability_id=capability.id,
                capability_confidence=capability_confidence,
                decision_output=DecisionOutput.CLARIFY,
                execution_policy=execution_policy,
                clarification_reason=f"Capability confidence {capability_confidence:.2f} is below threshold {self.confidence_threshold:.2f}",
            )

        slot_bindings: Dict[str, SlotBinding] = {}
        missing_slots: List[str] = []
        ambiguous_slots: List[str] = []
        q_lower = query.lower()

        for slot in capability.slots:
            # Filter candidate entities by type constraint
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

            # Score entities for this slot
            scores: List[Tuple[ContextEntity, float]] = []
            for ent in valid_entities:
                s = 0.5
                val_str = str(ent.value).lower()
                # Check if exact entity value is mentioned in query
                if val_str in q_lower:
                    s += 2.0
                # Check label matching
                if ent.label and ent.label.lower() in slot.name.lower():
                    s += 1.0
                scores.append((ent, s))

            scores.sort(key=lambda x: x[1], reverse=True)
            best_ent, best_score = scores[0]

            # Check for ambiguity if 2+ entities exist
            if len(scores) > 1 and (best_score - scores[1][1]) <= self.ambiguity_margin and best_score < 2.0:
                ambiguous_slots.append(slot.name)

            # Determine whether this binding is actually type-valid
            actual_type_valid = (
                (slot.type == "integer" and (best_ent.type == "integer" or isinstance(best_ent.value, int) or (isinstance(best_ent.value, str) and best_ent.value.isdigit())))
                or (slot.type == "string" and isinstance(best_ent.value, str))
                or (slot.type not in {"integer", "string"})
            )

            slot_bindings[slot.name] = SlotBinding(
                slot_name=slot.name,
                bound_entity_id=best_ent.entity_id,
                bound_value=best_ent.value,
                confidence=min(1.0, best_score / 3.0),
                is_missing=False,
                is_type_valid=actual_type_valid,
            )

        if missing_slots:
            return CNSResult(
                selected_capability_id=capability.id,
                capability_confidence=capability_confidence,
                decision_output=DecisionOutput.CLARIFY,
                execution_policy=execution_policy,
                slot_bindings=slot_bindings,
                clarification_reason=f"Missing required argument(s): {', '.join(missing_slots)}",
            )

        if ambiguous_slots:
            return CNSResult(
                selected_capability_id=capability.id,
                capability_confidence=capability_confidence,
                decision_output=DecisionOutput.CLARIFY,
                execution_policy=execution_policy,
                slot_bindings=slot_bindings,
                clarification_reason=f"Ambiguous argument binding for: {', '.join(ambiguous_slots)}",
            )

        return CNSResult(
            selected_capability_id=capability.id,
            capability_confidence=capability_confidence,
            decision_output=DecisionOutput.EXECUTE,
            execution_policy=execution_policy,
            slot_bindings=slot_bindings,
        )
