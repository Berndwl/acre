"""Language-Neutral Multi-Intent Decomposition & Composition (Experiment 6).

Splits compound requests into semantic sub-intents and constructs typed dependency DAGs
without hardcoded conjunction words ('en', 'and', 'und', 'et', 'y').
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.intent_aware.catalog_contracts import ComponentSchema
from acre.universal_semantic.intent_engine import UniversalMultilingualIntentEngine
from acre.universal_semantic.schema_extractor import UniversalSchemaGuidedExtractor


@dataclass
class SubIntentPlan:
    segment_index: int
    raw_segment: str
    target_component: str
    canonical_intent: str
    extracted_entities: Dict[str, Any]
    dependencies: List[int] = field(default_factory=list)  # indices of parent sub-intents
    dependency_type: str = "INDEPENDENT"  # "INDEPENDENT", "INHERITS_CONTEXT", "FOLLOWS"


@dataclass
class MultiIntentDecompositionResult:
    query: str
    is_multi_intent: bool
    sub_plans: List[SubIntentPlan]
    dependency_edges: List[Tuple[int, int, str]]  # (source_idx, target_idx, edge_type)
    shared_context: Dict[str, Any]
    decomposition_latency_ms: float


class UniversalMultiIntentDecomposer:
    """Language-neutral multi-intent planner.
    
    Segments compound inputs using universal clause boundaries (punctuation, commas,
    conjunction-invariant boundaries) and builds a typed execution graph.
    """

    def __init__(
        self,
        intent_engine: Optional[UniversalMultilingualIntentEngine] = None,
        extractor: Optional[UniversalSchemaGuidedExtractor] = None,
    ) -> None:
        self.intent_engine = intent_engine or UniversalMultilingualIntentEngine()
        self.extractor = extractor or UniversalSchemaGuidedExtractor()

    def decompose(self, query: str) -> MultiIntentDecompositionResult:
        t0 = time.perf_counter()

        # 1. Segment using universal clause punctuation delimiters (commas, semicolons, newlines)
        raw_segments = [
            s.strip() for s in re.split(r"[,;，；\n]+", query)
            if len(s.strip()) > 5
        ]

        # If 1 or 0 segments from punctuation, this is not a multi-intent compound query
        if len(raw_segments) <= 1:
            lat_ms = (time.perf_counter() - t0) * 1000
            return MultiIntentDecompositionResult(
                query=query,
                is_multi_intent=False,
                sub_plans=[],
                dependency_edges=[],
                shared_context={},
                decomposition_latency_ms=lat_ms,
            )

        sub_plans: List[SubIntentPlan] = []
        shared_context: Dict[str, Any] = {}
        edges: List[Tuple[int, int, str]] = []

        # 2. Analyze each segment
        for idx, seg in enumerate(raw_segments):
            ret_res = self.intent_engine.retrieve(seg, top_k=2)
            cand = ret_res.top_candidate or (ret_res.candidates[0] if ret_res.candidates and ret_res.candidates[0].score >= 0.35 else None)
            if not cand or cand.score < 0.35:
                continue

            comp_id = cand.component_id
            schema = self.intent_engine.catalog[comp_id]

            # Extract entities using schema extractor
            ext_res = self.extractor.extract(seg, schema, context=shared_context)
            ent_dict = {k: v.normalized_value for k, v in ext_res.entities.items()}

            # Share context forward
            for k, v in ent_dict.items():
                if v is not None:
                    shared_context[k] = v

            dep_type = "INDEPENDENT"
            parent_deps = []
            if idx > 0:
                if "reminder" in comp_id or "calendar_event" in comp_id:
                    dep_type = "INHERITS_CONTEXT"
                    parent_deps = [idx - 1]
                    edges.append((idx - 1, idx, "INHERITS_CONTEXT"))

            sub_plans.append(
                SubIntentPlan(
                    segment_index=idx,
                    raw_segment=seg,
                    target_component=comp_id,
                    canonical_intent=cand.canonical_intent,
                    extracted_entities=ent_dict,
                    dependencies=parent_deps,
                    dependency_type=dep_type,
                )
            )

        # Multi-intent requires at least two distinct components or actions
        distinct_components = set(p.target_component for p in sub_plans)
        is_multi = len(sub_plans) > 1 and len(distinct_components) > 1
        lat_ms = (time.perf_counter() - t0) * 1000

        return MultiIntentDecompositionResult(
            query=query,
            is_multi_intent=is_multi,
            sub_plans=sub_plans,
            dependency_edges=edges,
            shared_context=shared_context,
            decomposition_latency_ms=lat_ms,
        )
