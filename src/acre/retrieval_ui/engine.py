"""Unified Retrieval-First Generative UI Engine for ACRE.

Coordinates component retrieval, pattern discovery, multi-intent decomposition,
deterministic composition, ACRE arbitration, and online feedback learning across 5 execution lanes.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict
from typing import Any, Dict, List, Optional

from src.acre.retrieval_ui.arbitrator import AcreUiArbitrator, ArbitrationDecision
from src.acre.retrieval_ui.composer import ComposedLayout, DeterministicComposer
from src.acre.retrieval_ui.decomposer import MultiIntentDecomposer
from src.acre.retrieval_ui.feedback import FeedbackMemoryStore
from src.acre.retrieval_ui.retriever import ComponentRetriever


class RetrievalUiEngine:
    """Unified engine for fast, modular, retrieval-first Generative UI."""

    def __init__(
        self,
        retriever: Optional[ComponentRetriever] = None,
        *,
        dimensions: int = 256,
        pooling_strategy: str = "MAX_SIM",
        commit_threshold: float = 0.65,
        ghost_threshold: float = 0.40,
        choose_margin: float = 0.05,
        feedback_path: Optional[str] = "results/retrieval_ui/feedback_memory.json",
    ) -> None:
        self.feedback_store = FeedbackMemoryStore(storage_path=feedback_path)
        self.retriever = retriever or ComponentRetriever(
            dimensions=dimensions,
            pooling_strategy=pooling_strategy,
            ambiguity_margin=choose_margin,
            feedback_store=self.feedback_store,
        )
        if self.retriever.feedback_store is None:
            self.retriever.feedback_store = self.feedback_store
        self.decomposer = MultiIntentDecomposer(self.retriever)
        self.composer = DeterministicComposer()
        self.arbitrator = AcreUiArbitrator(
            retriever=self.retriever,
            decomposer=self.decomposer,
            composer=self.composer,
            commit_threshold=commit_threshold,
            ghost_threshold=ghost_threshold,
            choose_margin=choose_margin,
        )
        self.feedback_store = FeedbackMemoryStore(storage_path=feedback_path)

    def evaluate_retrieval_first(
        self,
        query: str,
        policy: str = "RETRIEVAL_ONLY",
        apply_feedback: bool = True,
    ) -> Dict[str, Any]:
        """Runs the retrieval-first pipeline under the specified arbitration policy."""
        t0 = time.perf_counter()

        feedback_boosts = {}
        orig_store = self.retriever.feedback_store
        if not apply_feedback:
            self.retriever.feedback_store = None
        elif len(self.feedback_store._exemplars) > 0:
            provider = self.retriever._ensure_provider()
            from src.acre.developer_platform.embeddings import embed_with_role
            q_vec = embed_with_role(provider, [query], "QUERY")[0]
            base_retrieval = self.retriever.retrieve(query, top_k=5)
            _, feedback_boosts = self.feedback_store.augment_candidates(q_vec, base_retrieval.candidates)

        try:
            decision = self.arbitrator.arbitrate(query, policy=policy)
        finally:
            self.retriever.feedback_store = orig_store

        latency = round((time.perf_counter() - t0) * 1000, 3)

        return {
            "query": query,
            "policy": policy,
            "final_status": decision.final_status,
            "selected_intent": decision.selected_intent,
            "confidence": round(decision.confidence, 4),
            "layout": {
                "type": decision.layout.layout_type,
                "summary": decision.layout.summary_text,
                "cards": [
                    {
                        "component_id": c.component_id,
                        "title": c.title,
                        "data": c.card_data,
                        "source_text": c.source_text,
                        "confidence": round(c.confidence, 4),
                        "is_ghost": c.is_ghost,
                        "alternative_options": c.alternative_options,
                    }
                    for c in decision.layout.cards
                ],
                "metadata": decision.layout.metadata,
            },
            "shadow_agreement": decision.shadow_agreement,
            "shadow_decision": decision.shadow_decision,
            "feedback_boosts": feedback_boosts,
            "trace": decision.trace_events,
            "latency_ms": latency,
        }

    def evaluate_direct_llm(self, query: str) -> Dict[str, Any]:
        """Baseline Lane 1: Direct LLM classification via LM Studio / local Gemma."""
        from src.acre.demos.shapeshift import direct_llm
        t0 = time.perf_counter()
        res = direct_llm(query)
        latency = round((time.perf_counter() - t0) * 1000, 3)
        return {
            "query": query,
            "policy": "DIRECT_LLM",
            "final_status": "COMMITTED" if res.get("status") == "CLASSIFIED" else "FAILED",
            "selected_intent": res.get("intent"),
            "confidence": 1.0 if res.get("status") == "CLASSIFIED" else 0.0,
            "card": res.get("card"),
            "model": res.get("model"),
            "latency_ms": latency,
            "guardrails": res.get("guardrails", []),
            "error": res.get("error"),
        }

    def evaluate_decision_only(self, query: str) -> Dict[str, Any]:
        """Baseline Lane 2: ACRE + EmbeddingGemma 2 bounded choice provider."""
        return self.evaluate_retrieval_first(query, policy="DECISION_ONLY", apply_feedback=False)

    def compare_lanes(self, query: str) -> Dict[str, Any]:
        """Runs and compares all five experimental lanes side-by-side."""
        t0 = time.perf_counter()

        direct = self.evaluate_direct_llm(query)
        decision_only = self.evaluate_decision_only(query)
        retrieval_only = self.evaluate_retrieval_first(query, policy="RETRIEVAL_ONLY")
        retrieval_shadow = self.evaluate_retrieval_first(query, policy="RETRIEVAL_SHADOW")
        retrieval_cascaded = self.evaluate_retrieval_first(query, policy="CASCADED_FALLBACK")

        total_lat = round((time.perf_counter() - t0) * 1000, 3)

        return {
            "query": query,
            "total_latency_ms": total_lat,
            "lanes": {
                "direct_llm": direct,
                "acre_decision_only": decision_only,
                "retrieval_only": retrieval_only,
                "retrieval_shadow": retrieval_shadow,
                "retrieval_cascaded": retrieval_cascaded,
            },
        }

    def record_user_feedback(
        self,
        query: str,
        confirmed_intent: str,
        source: str = "USER_SELECTION",
    ) -> Dict[str, Any]:
        """Records an explicit user correction or selection to the feedback memory cache."""
        provider = self.retriever._ensure_provider()
        from src.acre.developer_platform.embeddings import embed_with_role
        q_vec = embed_with_role(provider, [query], "QUERY")[0]
        self.feedback_store.record_feedback(query, confirmed_intent, q_vec, source=source)
        return {
            "status": "FEEDBACK_RECORDED",
            "query": query,
            "confirmed_intent": confirmed_intent,
            "total_exemplars": len(self.feedback_store._exemplars),
        }
