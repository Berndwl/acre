"""ACRE Arbitration Engine for Generative UI.

Enforces calibrated confidence gating, multi-intent composition policy,
decision model shadowing, and cascaded fallback within ACRE's trust boundary.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from src.acre.retrieval_ui.composer import ComposedLayout, DeterministicComposer
from src.acre.retrieval_ui.decomposer import DecompositionResult, MultiIntentDecomposer
from src.acre.retrieval_ui.retriever import ComponentRetriever, RetrievalResult


@dataclass(frozen=True)
class ArbitrationDecision:
    policy: str  # "RETRIEVAL_ONLY", "RETRIEVAL_SHADOW", "CASCADED_FALLBACK", "DECISION_ONLY"
    final_status: str  # "COMMITTED", "GHOST_PROPOSAL", "CHOOSE_MODAL", "ABSTAINED"
    selected_intent: Optional[str]
    confidence: float
    layout: ComposedLayout
    shadow_agreement: Optional[bool] = None
    shadow_decision: Optional[Dict[str, Any]] = None
    trace_events: List[Dict[str, Any]] = field(default_factory=list)
    latency_ms: float = 0.0


class AcreUiArbitrator:
    """Arbitrates UI intent selection and layout composition under ACRE verification bounds."""

    def __init__(
        self,
        retriever: ComponentRetriever,
        decomposer: MultiIntentDecomposer,
        composer: DeterministicComposer,
        decision_provider: Any = None,
        *,
        commit_threshold: float = 0.65,
        ghost_threshold: float = 0.40,
        choose_margin: float = 0.05,
    ) -> None:
        self.retriever = retriever
        self.decomposer = decomposer
        self.composer = composer
        self.decision_provider = decision_provider
        self.commit_threshold = commit_threshold
        self.ghost_threshold = ghost_threshold
        self.choose_margin = choose_margin

    def _ensure_decision_provider(self) -> Any:
        if self.decision_provider is None:
            from src.acre.developer_platform.decision_maker import EmbeddingGemma2ChoiceProvider
            self.decision_provider = EmbeddingGemma2ChoiceProvider(
                self.retriever._provider,
                ambiguity_margin=self.choose_margin,
            )
        return self.decision_provider

    def _call_decision_model(self, text: str) -> Dict[str, Any]:
        """Invokes the bounded ACRE Decision Model over atomic card choices."""
        from src.acre.developer_platform.decision_maker import DecisionCandidate, DecisionRequest
        from src.acre.retrieval_ui.components import ATOMIC_COMPONENTS

        provider = self._ensure_decision_provider()
        candidates = [DecisionCandidate(c.id, c.description) for c in ATOMIC_COMPONENTS]
        req = DecisionRequest(
            context=text,
            instructions="Which UI card type best satisfies this user request?",
        )
        res = provider.choose(req, candidates)
        return {
            "selected_id": res.selected_id,
            "confidence": res.confidence,
            "prediction_set": res.prediction_set,
            "probabilities": res.probabilities,
            "provider": res.provider,
        }

    def arbitrate(
        self,
        query: str,
        *,
        policy: str = "RETRIEVAL_ONLY",
    ) -> ArbitrationDecision:
        t0 = time.perf_counter()
        trace: List[Dict[str, Any]] = []

        # Step 1: Decomposition
        decomp = self.decomposer.decompose(query)
        trace.append({
            "type": "UI_MULTI_INTENT_DECOMPOSED",
            "is_multi_intent": decomp.is_multi_intent,
            "span_count": len(decomp.spans),
            "matched_composite": decomp.matched_composite_pattern,
            "latency_ms": decomp.latency_ms,
        })

        # Branch A: Matched Composite Pattern
        if decomp.matched_composite_pattern:
            pattern_id = decomp.matched_composite_pattern
            conf = decomp.composite_confidence or 0.75
            status = "COMMITTED" if conf >= self.commit_threshold else "GHOST_PROPOSAL"
            layout = self.composer.compose_composite_pattern(pattern_id, query, conf)
            trace.append({
                "type": "UI_COMPOSITION_PLANNED",
                "layout_type": layout.layout_type,
                "pattern_id": pattern_id,
                "status": status,
            })
            total_lat = round((time.perf_counter() - t0) * 1000, 3)
            return ArbitrationDecision(
                policy=policy,
                final_status=status,
                selected_intent=pattern_id,
                confidence=conf,
                layout=layout,
                trace_events=trace,
                latency_ms=total_lat,
            )

        # Branch B: Multi-Span Stacked Composition
        if decomp.is_multi_intent and len(decomp.spans) > 1:
            spans_data = []
            for s in decomp.spans:
                spans_data.append((s.primary_intent, s.text, s.confidence))
            layout = self.composer.compose_stacked(spans_data)
            avg_conf = sum(s.confidence for s in decomp.spans) / len(decomp.spans)
            status = "COMMITTED" if avg_conf >= self.commit_threshold else "GHOST_PROPOSAL"
            trace.append({
                "type": "UI_COMPOSITION_PLANNED",
                "layout_type": layout.layout_type,
                "span_count": len(spans_data),
                "status": status,
            })
            total_lat = round((time.perf_counter() - t0) * 1000, 3)
            return ArbitrationDecision(
                policy=policy,
                final_status=status,
                selected_intent=f"multi[{'+'.join(s[0] for s in spans_data)}]",
                confidence=avg_conf,
                layout=layout,
                trace_events=trace,
                latency_ms=total_lat,
            )

        # Branch C: Single-Intent Arbitration
        single_span = decomp.spans[0]
        retrieval = single_span.retrieval
        cands = retrieval.candidates
        top1 = cands[0] if cands else None
        top2 = cands[1] if len(cands) > 1 else None

        trace.append({
            "type": "UI_INTENT_RETRIEVED",
            "top1": top1.component_id if top1 else None,
            "score1": top1.score if top1 else 0.0,
            "top2": top2.component_id if top2 else None,
            "margin": retrieval.margin,
            "ambiguous": retrieval.ambiguous,
        })

        # Evaluate policy variations
        shadow_decision: Optional[Dict[str, Any]] = None
        shadow_agreement: Optional[bool] = None

        if policy == "RETRIEVAL_SHADOW":
            shadow_decision = self._call_decision_model(query)
            shadow_agreement = (shadow_decision["selected_id"] == top1.component_id) if top1 else False
            trace.append({
                "type": "ACRE_DECISION_SHADOW_COMPLETED",
                "shadow_intent": shadow_decision["selected_id"],
                "shadow_confidence": shadow_decision["confidence"],
                "agrees_with_retrieval": shadow_agreement,
            })

        elif policy == "CASCADED_FALLBACK":
            # If retrieval is ambiguous or score is moderate, delegate to decision model
            if retrieval.ambiguous or (top1 and top1.score < self.commit_threshold):
                fb_dec = self._call_decision_model(query)
                trace.append({
                    "type": "ACRE_DECISION_FALLBACK_TRIGGERED",
                    "reason": "AMBIGUOUS" if retrieval.ambiguous else "LOW_CONFIDENCE",
                    "fallback_selected": fb_dec["selected_id"],
                    "fallback_confidence": fb_dec["confidence"],
                })
                fb_intent = fb_dec["selected_id"]
                fb_conf = fb_dec["confidence"]
                layout = self.composer.compose_single(fb_intent, query, fb_conf, is_ghost=False)
                total_lat = round((time.perf_counter() - t0) * 1000, 3)
                return ArbitrationDecision(
                    policy=policy,
                    final_status="COMMITTED",
                    selected_intent=fb_intent,
                    confidence=fb_conf,
                    layout=layout,
                    shadow_decision=fb_dec,
                    trace_events=trace,
                    latency_ms=total_lat,
                )

        elif policy == "DECISION_ONLY":
            dec_result = self._call_decision_model(query)
            dec_intent = dec_result["selected_id"]
            dec_conf = dec_result["confidence"]
            layout = self.composer.compose_single(dec_intent, query, dec_conf)
            total_lat = round((time.perf_counter() - t0) * 1000, 3)
            return ArbitrationDecision(
                policy=policy,
                final_status="COMMITTED",
                selected_intent=dec_intent,
                confidence=dec_conf,
                layout=layout,
                shadow_decision=dec_result,
                trace_events=trace,
                latency_ms=total_lat,
            )

        # Standard Retrieval-First Gating Logic
        if not top1 or top1.score < self.ghost_threshold:
            # Low confidence: abstain and fall back to note
            layout = self.composer.compose_single("note", query, top1.score if top1 else 0.0)
            status = "ABSTAINED"
            selected = "note"
        elif retrieval.ambiguous and top2 and (top1.score - top2.score <= self.choose_margin):
            # Ambiguous near-tie: present choose modal
            layout = self.composer.compose_choose_modal(top1.component_id, top2.component_id, query, top1.score, top2.score)
            status = "CHOOSE_MODAL"
            selected = None
        elif top1.score < self.commit_threshold:
            # Moderate confidence: ghost card
            layout = self.composer.compose_single(top1.component_id, query, top1.score, is_ghost=True, alt_options=[top2.component_id] if top2 else [])
            status = "GHOST_PROPOSAL"
            selected = top1.component_id
        else:
            # High confidence: committed card
            layout = self.composer.compose_single(top1.component_id, query, top1.score, is_ghost=False)
            status = "COMMITTED"
            selected = top1.component_id

        trace.append({
            "type": "ACRE_ARBITRATION_COMPLETED",
            "policy": policy,
            "final_status": status,
            "selected_intent": selected,
        })

        total_lat = round((time.perf_counter() - t0) * 1000, 3)
        return ArbitrationDecision(
            policy=policy,
            final_status=status,
            selected_intent=selected,
            confidence=top1.score if top1 else 0.0,
            layout=layout,
            shadow_agreement=shadow_agreement,
            shadow_decision=shadow_decision,
            trace_events=trace,
            latency_ms=total_lat,
        )
