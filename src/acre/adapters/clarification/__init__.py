"""ACRE Adapters: Clarification (PC-DAG-ActiveSense).

Provides Paraconsistent Conformal DAG Active Sensing (PC-DAG-ActiveSense):
- Conditioned Credal Factor Graphs with Context-Specific Independence (CSI) & Vacuum Simplex Gating
- Submodular Value-of-Information (VoI) over Multimodal Actions (DOM_EXPAND, IMAGE_CROP, HUMAN_CLARIFY)
- Hick-Hyman Cognitive Cost Scaling & Dual Knapsack Lagrangian Budget Pacing
- 4-Valued Belnap-Dunn Bilattice State Transitions, Refusal Handling (N), and Conflict Convex-Hull Expansion (B)
- Emission Gate Soundness & Maximal Certifiable Residue (MCR) Extraction.
"""

from src.acre.adapters.clarification.contracts import (
    ActiveSensingPlanResult,
    CandidateBelnapValuation,
    EmissionAuditEntry,
    EmissionNodeStatus,
    FieldDomainKind,
    MultimodalSensingAction,
    PlanningStepTrace,
    SchemaFieldNode,
    SensingActionType,
    SensorObservation,
    VoIEvaluation,
)
from src.acre.adapters.clarification.credal_dag import CredalFactorDAG, NodeCredalState
from src.acre.adapters.clarification.planner import PCDAGActiveSensePlanner

__all__ = [
    "ActiveSensingPlanResult",
    "CandidateBelnapValuation",
    "CredalFactorDAG",
    "EmissionAuditEntry",
    "EmissionNodeStatus",
    "FieldDomainKind",
    "MultimodalSensingAction",
    "NodeCredalState",
    "PCDAGActiveSensePlanner",
    "PlanningStepTrace",
    "SchemaFieldNode",
    "SensingActionType",
    "SensorObservation",
    "VoIEvaluation",
]
