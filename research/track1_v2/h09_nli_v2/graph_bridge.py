"""ACRE Semantic Graph Bridge for Conflict Proposal and Provenance Representation (v2)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from acre.structured_semantics.canonical_graph import (
    CanonicalSemanticGraph,
    ExecutionPolicy,
    ProvenanceType,
    SemanticNode,
    SemanticNodeType as NT,
    SemanticRelationType as RT,
)
from .contracts import ComparisonLabel, ComparatorPredictionV2, ConflictTestCaseV2


def build_conflict_graph_v2(
    case: ConflictTestCaseV2,
    prediction: ComparatorPredictionV2,
    comparator_name: str,
) -> CanonicalSemanticGraph:
    """Build a typed CanonicalSemanticGraph representing candidates, sources, and conflict edges.

    Adheres strictly to ACRE provenance standards:
    - Source fragments are marked ProvenanceType.SOURCE_DOCUMENT with exact quotes.
    - Any CONFLICTS_WITH edge is explicitly a MACHINE_PROPOSAL with:
      'scope': 'research_proposal_not_ground_truth'
      'independent_truth_verified': False
      'model_id': prediction.model_id
    - Immutable field, source, and time data remain intact.
    - Does NOT alter ground-truth facts.
    """
    graph_id = f"graph_conflict_v2_{case.id}_{comparator_name}"
    graph = CanonicalSemanticGraph(
        graph_id=graph_id,
        query=f"Verify conflict on attribute '{case.attribute}' for {case.entity}",
        execution_policy=ExecutionPolicy.CLARIFICATION_REQUIRED if prediction.is_conflict else ExecutionPolicy.VIEW,
        metadata={
            "case_id": case.id,
            "category": case.category,
            "attribute": case.attribute,
            "entity": case.entity,
            "comparator": comparator_name,
            "predicted_label": prediction.predicted_label.value,
            "ground_truth": case.ground_truth.value,
            "verification_scope": "research_conflict_detection_v2",
            "independent_source_truth_verified": False,
            "model_id": prediction.model_id,
        },
    )

    # 1. Entity Node
    entity_id = f"entity_{case.id}"
    graph.add_node(
        SemanticNode(
            id=entity_id,
            node_type=NT.ENTITY,
            value=case.entity,
            confidence=1.0,
            attributes={"name": case.entity, "category": case.category},
            provenance=ProvenanceType.DEFAULT_FALLBACK,
        )
    )

    # 2. Attribute Node
    attr_id = f"attr_{case.id}_{case.attribute}"
    graph.add_node(
        SemanticNode(
            id=attr_id,
            node_type=NT.ATTRIBUTE,
            value=case.attribute,
            confidence=1.0,
            attributes={
                "attribute_name": case.attribute,
                "description": case.attribute_description,
            },
            provenance=ProvenanceType.DEFAULT_FALLBACK,
        )
    )
    graph.add_edge(entity_id, RT.HAS_ATTRIBUTE, attr_id, provenance="SERVER_REGISTRY")

    # 3. Source Document / Fragment A
    doc_a_id = f"doc_{case.id}_a"
    graph.add_node(
        SemanticNode(
            id=doc_a_id,
            node_type=NT.FILE,
            value=case.claim_a.doc_id,
            attributes={"doc_id": case.claim_a.doc_id, "timestamp": case.claim_a.timestamp},
            provenance=ProvenanceType.SOURCE_DOCUMENT,
        )
    )

    frag_a_id = f"frag_{case.id}_a"
    graph.add_node(
        SemanticNode(
            id=frag_a_id,
            node_type=NT.ATTRIBUTE,
            value=case.claim_a.quote,
            attributes={
                "quote": case.claim_a.quote,
                "timestamp": case.claim_a.timestamp,
                "scope": "verbatim_source_span",
            },
            provenance=ProvenanceType.SOURCE_DOCUMENT,
        )
    )
    graph.add_edge(frag_a_id, RT.REFERS_TO, doc_a_id, provenance="EXACT_SOURCE_SPAN")

    # Candidate Node A
    cand_a_id = f"cand_{case.id}_a"
    graph.add_node(
        SemanticNode(
            id=cand_a_id,
            node_type=NT.CONCEPT,
            value=case.claim_a.quote,
            attributes={"timestamp": case.claim_a.timestamp, "origin_doc": case.claim_a.doc_id},
            provenance=ProvenanceType.MACHINE_PROPOSAL,
        )
    )
    graph.add_edge(attr_id, RT.HAS_VALUE, cand_a_id, provenance="EXTRACTION_PROPOSAL")
    graph.add_edge(
        cand_a_id,
        RT.SUPPORTED_BY,
        frag_a_id,
        provenance="EXACT_SOURCE_SPAN",
        attributes={"scope": "verbatim_span_only"},
    )

    # 4. Source Document / Fragment B
    doc_b_id = f"doc_{case.id}_b"
    graph.add_node(
        SemanticNode(
            id=doc_b_id,
            node_type=NT.FILE,
            value=case.claim_b.doc_id,
            attributes={"doc_id": case.claim_b.doc_id, "timestamp": case.claim_b.timestamp},
            provenance=ProvenanceType.SOURCE_DOCUMENT,
        )
    )

    frag_b_id = f"frag_{case.id}_b"
    graph.add_node(
        SemanticNode(
            id=frag_b_id,
            node_type=NT.ATTRIBUTE,
            value=case.claim_b.quote,
            attributes={
                "quote": case.claim_b.quote,
                "timestamp": case.claim_b.timestamp,
                "scope": "verbatim_source_span",
            },
            provenance=ProvenanceType.SOURCE_DOCUMENT,
        )
    )
    graph.add_edge(frag_b_id, RT.REFERS_TO, doc_b_id, provenance="EXACT_SOURCE_SPAN")

    # Candidate Node B
    cand_b_id = f"cand_{case.id}_b"
    graph.add_node(
        SemanticNode(
            id=cand_b_id,
            node_type=NT.CONCEPT,
            value=case.claim_b.quote,
            attributes={"timestamp": case.claim_b.timestamp, "origin_doc": case.claim_b.doc_id},
            provenance=ProvenanceType.MACHINE_PROPOSAL,
        )
    )
    graph.add_edge(attr_id, RT.HAS_VALUE, cand_b_id, provenance="EXTRACTION_PROPOSAL")
    graph.add_edge(
        cand_b_id,
        RT.SUPPORTED_BY,
        frag_b_id,
        provenance="EXACT_SOURCE_SPAN",
        attributes={"scope": "verbatim_span_only"},
    )

    # 5. Proposed Conflict Edge or Relation
    edge_attrs = {
        "scope": "research_proposal_not_ground_truth",
        "detection_method": comparator_name,
        "model_id": prediction.model_id,
        "rationale": prediction.rationale,
        "independent_truth_verified": False,
    }

    if prediction.predicted_label == ComparisonLabel.CONTRADICTS:
        graph.add_edge(
            cand_a_id,
            "CONFLICTS_WITH",
            cand_b_id,
            confidence=prediction.confidence,
            provenance="MACHINE_PROPOSAL",
            attributes=edge_attrs,
        )
    elif prediction.predicted_label == ComparisonLabel.TEMPORAL_UPDATE:
        update_attrs = dict(edge_attrs)
        update_attrs.update({
            "scope": "temporal_sequence_not_conflict",
            "time_a": case.claim_a.timestamp,
            "time_b": case.claim_b.timestamp,
        })
        graph.add_edge(
            cand_a_id,
            "TEMPORAL_UPDATE",
            cand_b_id,
            confidence=prediction.confidence,
            provenance="MACHINE_PROPOSAL",
            attributes=update_attrs,
        )
    elif prediction.predicted_label == ComparisonLabel.COMPLEMENTARY_UNIT:
        unit_attrs = dict(edge_attrs)
        unit_attrs["scope"] = "unit_variant_not_conflict"
        graph.add_edge(
            cand_a_id,
            "COMPLEMENTARY_UNIT",
            cand_b_id,
            confidence=prediction.confidence,
            provenance="MACHINE_PROPOSAL",
            attributes=unit_attrs,
        )
    elif prediction.predicted_label == ComparisonLabel.ENTAILS:
        entail_attrs = dict(edge_attrs)
        entail_attrs["scope"] = "equivalent_formulation"
        graph.add_edge(
            cand_a_id,
            RT.SEMANTICALLY_SIMILAR,
            cand_b_id,
            confidence=prediction.confidence,
            provenance="SEMANTIC_ENTAILMENT",
            attributes=entail_attrs,
        )
    elif prediction.predicted_label == ComparisonLabel.UNKNOWN:
        unk_attrs = dict(edge_attrs)
        unk_attrs["scope"] = "unknown_evidence_relationship"
        graph.add_edge(
            cand_a_id,
            "UNKNOWN_RELATION",
            cand_b_id,
            confidence=prediction.confidence,
            provenance="MACHINE_PROPOSAL",
            attributes=unk_attrs,
        )

    return graph
