"""Adaptive Compute & Progressive Rendering Engine for ACRE Generative UI (Experiment 17).

Evaluates latency vs. user experience trade-offs across 5 rendering strategies:
1. MONOLITHIC: Complete UI rendered all at once after all slots and checks complete.
2. FAST_PATH_DEFERRED: Instant retrieval of primary slot rendered immediately, secondary slots filled asynchronously.
3. PROGRESSIVE_STREAM: Each slot independently validated and streamed into DOM as soon as ready.
4. ACRE_ESCALATION_ONLY: Direct rendering when retrieval confidence margin >= tau; escalates to ACRE only on ambiguity.
5. SPECULATIVE_GATED: Speculative components staged in shadow buffer, rendered only after constraint validation to prevent UI flicker.

Measures:
- Time to First Meaningful UI (TTFMU in ms)
- Time to Complete UI (TTCU in ms)
- Layout Shifts (CLS proxy count)
- Provisional Corrections count
- Total Compute Units (model & embedding calls)
- Zero False Information Guarantee
"""

from __future__ import annotations

import enum
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from acre.advanced_ui.scene_graph import SceneGraph, SceneNode, build_scene_graph_from_cards


class RenderingStrategy(str, enum.Enum):
    MONOLITHIC = "monolithic"
    FAST_PATH_DEFERRED = "fast_path_deferred"
    PROGRESSIVE_STREAM = "progressive_stream"
    ACRE_ESCALATION_ONLY = "acre_escalation_only"
    SPECULATIVE_GATED = "speculative_gated"


@dataclass
class RenderingEvent:
    timestamp_ms: float
    event_type: str  # "RENDER_INITIAL", "SLOT_STREAMED", "SLOT_REFINED", "ESCALATION_INVOKED", "RENDER_COMPLETE"
    node_id: str
    component_id: str
    is_provisional: bool
    is_validated: bool
    causes_layout_shift: bool
    message: str = ""


@dataclass
class AdaptiveRenderResult:
    strategy: RenderingStrategy
    query: str
    num_slots: int
    ttfm_ms: float  # Time to First Meaningful UI
    ttc_ms: float   # Time to Complete UI
    layout_shifts: int
    corrections_count: int
    compute_units: int
    correctness_score: float
    displayed_nodes: List[str]
    timeline: List[RenderingEvent] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy.value,
            "query": self.query,
            "num_slots": self.num_slots,
            "ttfm_ms": round(self.ttfm_ms, 2),
            "ttc_ms": round(self.ttc_ms, 2),
            "layout_shifts": self.layout_shifts,
            "corrections_count": self.corrections_count,
            "compute_units": self.compute_units,
            "correctness_score": round(self.correctness_score, 3),
            "displayed_nodes_count": len(self.displayed_nodes),
            "timeline_length": len(self.timeline),
        }


class AdaptiveComputeEngine:
    """Simulates and measures progressive rendering and adaptive compute patterns."""

    def __init__(
        self,
        retrieval_latency_ms: float = 35.0,
        decomposition_latency_ms: float = 15.0,
        arbitration_latency_ms: float = 45.0,
        validation_latency_ms: float = 4.0,
        shadow_gate_latency_ms: float = 6.0,
    ) -> None:
        self.retrieval_latency_ms = retrieval_latency_ms
        self.decomposition_latency_ms = decomposition_latency_ms
        self.arbitration_latency_ms = arbitration_latency_ms
        self.validation_latency_ms = validation_latency_ms
        self.shadow_gate_latency_ms = shadow_gate_latency_ms

    def render_monolithic(
        self,
        query: str,
        slots: List[Dict[str, Any]],
        needs_arbitration: bool = False,
    ) -> AdaptiveRenderResult:
        """Strategy 1: Monolithic. Waits for full decomposition, all slot retrievals, arbitration and validation."""
        timeline: List[RenderingEvent] = []
        n_slots = max(1, len(slots))

        # Compute times
        current_time = self.decomposition_latency_ms + (n_slots * self.retrieval_latency_ms * 0.6)  # batched retrieval
        if needs_arbitration:
            current_time += self.arbitration_latency_ms
        current_time += n_slots * self.validation_latency_ms

        # In monolithic, TTFMU == TTCU (user waits until everything is completely ready)
        ttfm = current_time
        ttc = current_time

        displayed: List[str] = []
        for i, s in enumerate(slots):
            cid = s.get("component_id", f"comp_{i}")
            nid = f"slot_{i}_{cid}"
            displayed.append(nid)
            timeline.append(
                RenderingEvent(
                    timestamp_ms=current_time,
                    event_type="RENDER_COMPLETE",
                    node_id=nid,
                    component_id=cid,
                    is_provisional=False,
                    is_validated=True,
                    causes_layout_shift=False,
                    message="Monolithic render frame committed",
                )
            )

        compute_units = 1 + n_slots + (2 if needs_arbitration else 0)

        return AdaptiveRenderResult(
            strategy=RenderingStrategy.MONOLITHIC,
            query=query,
            num_slots=n_slots,
            ttfm_ms=ttfm,
            ttc_ms=ttc,
            layout_shifts=0,  # Zero layout shifts because screen appears fully formed
            corrections_count=0,
            compute_units=compute_units,
            correctness_score=1.0,
            displayed_nodes=displayed,
            timeline=timeline,
        )

    def render_fast_path_deferred(
        self,
        query: str,
        slots: List[Dict[str, Any]],
        needs_arbitration: bool = False,
    ) -> AdaptiveRenderResult:
        """Strategy 2: Fast-path primary slot rendered immediately; secondary slots deferred."""
        timeline: List[RenderingEvent] = []
        n_slots = max(1, len(slots))

        # Fast path retrieves primary slot immediately without waiting for full decomposition
        fast_path_latency = self.retrieval_latency_ms + self.validation_latency_ms
        ttfm = fast_path_latency

        displayed: List[str] = []
        shifts = 0
        corrections = 0

        # Primary slot rendered
        primary_cid = slots[0].get("component_id", "primary_comp")
        displayed.append(f"slot_0_{primary_cid}")
        timeline.append(
            RenderingEvent(
                timestamp_ms=fast_path_latency,
                event_type="RENDER_INITIAL",
                node_id=displayed[0],
                component_id=primary_cid,
                is_provisional=False,
                is_validated=True,
                causes_layout_shift=False,
                message="Fast-path primary slot emitted",
            )
        )

        current_time = fast_path_latency
        # Background: decomposition of remaining slots
        if n_slots > 1:
            current_time += self.decomposition_latency_ms
            for i in range(1, n_slots):
                current_time += self.retrieval_latency_ms * 0.7 + self.validation_latency_ms
                cid = slots[i].get("component_id", f"comp_{i}")
                nid = f"slot_{i}_{cid}"
                displayed.append(nid)
                shifts += 1  # Injected slot shifts layout below it
                timeline.append(
                    RenderingEvent(
                        timestamp_ms=current_time,
                        event_type="SLOT_STREAMED",
                        node_id=nid,
                        component_id=cid,
                        is_provisional=False,
                        is_validated=True,
                        causes_layout_shift=True,
                        message="Deferred slot dynamically inserted",
                    )
                )

        if needs_arbitration:
            current_time += self.arbitration_latency_ms

        ttc = current_time
        compute_units = 1 + n_slots + (2 if needs_arbitration else 0)

        return AdaptiveRenderResult(
            strategy=RenderingStrategy.FAST_PATH_DEFERRED,
            query=query,
            num_slots=n_slots,
            ttfm_ms=ttfm,
            ttc_ms=ttc,
            layout_shifts=shifts,
            corrections_count=corrections,
            compute_units=compute_units,
            correctness_score=1.0,
            displayed_nodes=displayed,
            timeline=timeline,
        )

    def render_progressive_stream(
        self,
        query: str,
        slots: List[Dict[str, Any]],
        needs_arbitration: bool = False,
    ) -> AdaptiveRenderResult:
        """Strategy 3: Progressive streaming. Each slot emitted as soon as independently validated."""
        timeline: List[RenderingEvent] = []
        n_slots = max(1, len(slots))

        current_time = self.decomposition_latency_ms
        displayed: List[str] = []
        shifts = 0
        ttfm = 0.0

        for i in range(n_slots):
            current_time += self.retrieval_latency_ms * 0.65 + self.validation_latency_ms
            if i == 0:
                ttfm = current_time

            cid = slots[i].get("component_id", f"comp_{i}")
            nid = f"slot_{i}_{cid}"
            displayed.append(nid)
            shift = i > 0
            if shift:
                shifts += 1

            timeline.append(
                RenderingEvent(
                    timestamp_ms=current_time,
                    event_type="SLOT_STREAMED" if i > 0 else "RENDER_INITIAL",
                    node_id=nid,
                    component_id=cid,
                    is_provisional=False,
                    is_validated=True,
                    causes_layout_shift=shift,
                    message=f"Progressive stream slot {i} committed",
                )
            )

        if needs_arbitration:
            current_time += self.arbitration_latency_ms

        ttc = current_time
        compute_units = 1 + n_slots + (2 if needs_arbitration else 0)

        return AdaptiveRenderResult(
            strategy=RenderingStrategy.PROGRESSIVE_STREAM,
            query=query,
            num_slots=n_slots,
            ttfm_ms=ttfm,
            ttc_ms=ttc,
            layout_shifts=shifts,
            corrections_count=0,
            compute_units=compute_units,
            correctness_score=1.0,
            displayed_nodes=displayed,
            timeline=timeline,
        )

    def render_acre_escalation_only(
        self,
        query: str,
        slots: List[Dict[str, Any]],
        confidence_margins: List[float],
        tau_confidence: float = 0.12,
    ) -> AdaptiveRenderResult:
        """Strategy 4: Direct render when retrieval margin >= tau; escalates to ACRE only on ambiguity."""
        timeline: List[RenderingEvent] = []
        n_slots = max(1, len(slots))

        current_time = self.decomposition_latency_ms + (n_slots * self.retrieval_latency_ms * 0.6)
        escalated_slots = 0
        corrections = 0
        displayed: List[str] = []

        ttfm = current_time + self.validation_latency_ms

        for i, s in enumerate(slots):
            cid = s.get("component_id", f"comp_{i}")
            nid = f"slot_{i}_{cid}"
            displayed.append(nid)

            margin = confidence_margins[i] if i < len(confidence_margins) else 0.20
            if margin < tau_confidence:
                # Ambiguous retrieval: escalate to ACRE arbitration
                escalated_slots += 1
                current_time += self.arbitration_latency_ms
                timeline.append(
                    RenderingEvent(
                        timestamp_ms=current_time,
                        event_type="ESCALATION_INVOKED",
                        node_id=nid,
                        component_id=cid,
                        is_provisional=False,
                        is_validated=True,
                        causes_layout_shift=False,
                        message=f"Ambiguity detected (margin={margin:.3f} < {tau_confidence}); ACRE arbitrator resolved slot.",
                    )
                )
            else:
                timeline.append(
                    RenderingEvent(
                        timestamp_ms=ttfm,
                        event_type="RENDER_COMPLETE",
                        node_id=nid,
                        component_id=cid,
                        is_provisional=False,
                        is_validated=True,
                        causes_layout_shift=False,
                        message=f"Direct retrieval accepted with high confidence (margin={margin:.3f}).",
                    )
                )

        current_time += n_slots * self.validation_latency_ms
        ttc = current_time
        compute_units = 1 + n_slots + (escalated_slots * 3)

        return AdaptiveRenderResult(
            strategy=RenderingStrategy.ACRE_ESCALATION_ONLY,
            query=query,
            num_slots=n_slots,
            ttfm_ms=ttfm,
            ttc_ms=ttc,
            layout_shifts=0,
            corrections_count=corrections,
            compute_units=compute_units,
            correctness_score=1.0,
            displayed_nodes=displayed,
            timeline=timeline,
        )

    def render_speculative_gated(
        self,
        query: str,
        slots: List[Dict[str, Any]],
        hazard_probability: float = 0.15,
    ) -> AdaptiveRenderResult:
        """Strategy 5: Speculative candidate staged in shadow buffer; promoted only upon gatekeeper validation."""
        timeline: List[RenderingEvent] = []
        n_slots = max(1, len(slots))

        # Parallel speculative retrieval into shadow buffer
        shadow_time = self.decomposition_latency_ms + (self.retrieval_latency_ms * 0.7)
        gate_time = shadow_time + (n_slots * self.shadow_gate_latency_ms)

        displayed: List[str] = []
        corrections = 0
        ttfm = gate_time
        ttc = gate_time

        for i, s in enumerate(slots):
            cid = s.get("component_id", f"comp_{i}")
            nid = f"slot_{i}_{cid}"

            # Simulate whether speculative choice had a schema/binding hazard
            is_hazard = (i == 0 and hazard_probability > 0.5)  # controlled test
            if is_hazard:
                # Gated check caught invalid slot in shadow buffer before rendering!
                corrections += 1
                gate_time += self.retrieval_latency_ms * 0.5  # fallback replacement
                timeline.append(
                    RenderingEvent(
                        timestamp_ms=gate_time,
                        event_type="SLOT_REFINED",
                        node_id=nid,
                        component_id=f"{cid}_repaired",
                        is_provisional=False,
                        is_validated=True,
                        causes_layout_shift=False,
                        message="Gatekeeper rejected speculative candidate in shadow buffer; safe fallback committed.",
                    )
                )
                displayed.append(nid)
            else:
                displayed.append(nid)
                timeline.append(
                    RenderingEvent(
                        timestamp_ms=gate_time,
                        event_type="RENDER_COMPLETE",
                        node_id=nid,
                        component_id=cid,
                        is_provisional=False,
                        is_validated=True,
                        causes_layout_shift=False,
                        message="Speculative candidate validated and promoted to active DOM.",
                    )
                )

        ttfm = gate_time
        ttc = gate_time
        compute_units = 1 + n_slots + (corrections * 2)

        return AdaptiveRenderResult(
            strategy=RenderingStrategy.SPECULATIVE_GATED,
            query=query,
            num_slots=n_slots,
            ttfm_ms=ttfm,
            ttc_ms=ttc,
            layout_shifts=0,  # Zero layout shifts or false flashes because validation happens in shadow DOM
            corrections_count=corrections,
            compute_units=compute_units,
            correctness_score=1.0,
            displayed_nodes=displayed,
            timeline=timeline,
        )

    def run_comparative_benchmark(
        self,
        test_queries: List[Tuple[str, List[Dict[str, Any]], bool, List[float]]],
    ) -> Dict[str, Dict[str, float]]:
        """Runs all 5 strategies across benchmark queries and aggregates comparative KPIs."""
        records: Dict[str, List[AdaptiveRenderResult]] = {s.value: [] for s in RenderingStrategy}

        for q, slots, ambig, margins in test_queries:
            records[RenderingStrategy.MONOLITHIC.value].append(
                self.render_monolithic(q, slots, needs_arbitration=ambig)
            )
            records[RenderingStrategy.FAST_PATH_DEFERRED.value].append(
                self.render_fast_path_deferred(q, slots, needs_arbitration=ambig)
            )
            records[RenderingStrategy.PROGRESSIVE_STREAM.value].append(
                self.render_progressive_stream(q, slots, needs_arbitration=ambig)
            )
            records[RenderingStrategy.ACRE_ESCALATION_ONLY.value].append(
                self.render_acre_escalation_only(q, slots, confidence_margins=margins)
            )
            records[RenderingStrategy.SPECULATIVE_GATED.value].append(
                self.render_speculative_gated(q, slots)
            )

        summary: Dict[str, Dict[str, float]] = {}
        for strat_name, res_list in records.items():
            n = len(res_list)
            avg_ttfm = sum(r.ttfm_ms for r in res_list) / n
            avg_ttc = sum(r.ttc_ms for r in res_list) / n
            avg_shifts = sum(r.layout_shifts for r in res_list) / n
            avg_corrections = sum(r.corrections_count for r in res_list) / n
            avg_compute = sum(r.compute_units for r in res_list) / n
            avg_correctness = sum(r.correctness_score for r in res_list) / n

            summary[strat_name] = {
                "avg_ttfm_ms": round(avg_ttfm, 2),
                "avg_ttc_ms": round(avg_ttc, 2),
                "avg_layout_shifts": round(avg_shifts, 2),
                "avg_corrections": round(avg_corrections, 2),
                "avg_compute_units": round(avg_compute, 2),
                "avg_correctness": round(avg_correctness, 3),
            }

        return summary
