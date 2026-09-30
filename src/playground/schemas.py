"""
Pydantic Schemas for the CR-LDT V4.1 Playground API.
"""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Union
from pydantic import BaseModel, Field


# =========================================================================
# Shared Domain Models
# =========================================================================

class EntityItem(BaseModel):
    id: int = Field(..., description="Unique integer ID of the entity in the graph", examples=[0])
    name: str = Field(..., description="Canonical entity or proposition name", examples=["coolant pump"])


class EvidenceItem(BaseModel):
    entity: str = Field(..., description="Entity name associated with the evidence", examples=["coolant pump"])
    entity_id: Optional[int] = Field(None, description="Entity integer index if known", examples=[0])
    state: str = Field(..., description="Belief state: UNKNOWN, TRUE, FALSE, or CONFLICT", examples=["FALSE"])
    confidence: float = Field(0.99, description="Confidence score in [0, 1]", examples=[0.99])
    source: Optional[str] = Field(None, description="Source sentence or provenance record", examples=["The coolant pump is not running."])


class RuleItem(BaseModel):
    source: str = Field(..., description="Antecedent entity name", examples=["coolant pump"])
    source_id: Optional[int] = Field(None, description="Antecedent entity index", examples=[0])
    target: str = Field(..., description="Consequent entity name", examples=["coolant circulating"])
    target_id: Optional[int] = Field(None, description="Consequent entity index", examples=[1])
    rule_type: int = Field(
        ...,
        description="Signed rule type: 0 (A -> B), 1 (A -> ~B), 2 (~A -> B), 3 (~A -> ~B)",
        examples=[3]
    )
    formula: Optional[str] = Field(None, description="Human-readable formula, e.g. '~A -> ~B'", examples=["~A -> ~B"])
    confidence: float = Field(0.98, description="Confidence score in [0, 1]", examples=[0.98])
    text: Optional[str] = Field(None, description="Raw rule sentence if available", examples=["If the coolant pump is not running, coolant does not circulate."])


# =========================================================================
# Compile Endpoint Models
# =========================================================================

class CompileRequest(BaseModel):
    text: Union[str, List[str]] = Field(
        ...,
        description="Arbitrary natural language text or list of sentences describing the scenario",
        examples=[[
            "The coolant pump is not running.",
            "If the coolant pump is not running, coolant does not circulate.",
            "If coolant does not circulate, reactor temperature rises."
        ]]
    )
    candidates: Optional[List[str]] = Field(
        None,
        description="Optional list of query candidate propositions to focus on",
        examples=[["coolant circulating", "reactor temperature rises"]]
    )


class CompileResponse(BaseModel):
    entities: List[EntityItem]
    evidence: List[EvidenceItem]
    rules: List[RuleItem]


# =========================================================================
# Reason Endpoint Models
# =========================================================================

class ReasonRequest(BaseModel):
    entities: List[Union[str, EntityItem]] = Field(
        ...,
        description="List of entity names or entity objects",
        examples=[["coolant pump", "coolant circulating", "reactor temperature rises"]]
    )
    evidence: List[EvidenceItem] = Field(
        ...,
        description="Initial evidence states",
        examples=[[
            {"entity": "coolant pump", "state": "FALSE", "source": "The coolant pump is not running."}
        ]]
    )
    rules: List[RuleItem] = Field(
        ...,
        description="Directed signed implication rules",
        examples=[[
            {"source": "coolant pump", "target": "coolant circulating", "rule_type": 3, "formula": "~A -> ~B"},
            {"source": "coolant circulating", "target": "reactor temperature rises", "rule_type": 2, "formula": "~A -> B"}
        ]]
    )
    steps: int = Field(16, description="Maximum recurrent inference iterations T", examples=[16])
    includeTrace: bool = Field(True, description="Whether to include step-by-step debug traces", examples=[True])


class BeliefItem(BaseModel):
    entity: str
    entity_id: int
    state: str = Field(..., description="Explicit 4-valued lattice belief: UNKNOWN, TRUE, FALSE, or CONFLICT")
    viability: float = Field(..., description="Continuous candidate viability score in [0, 1]")
    isEvidence: bool = Field(..., description="Whether this belief was provided as direct initial evidence")
    probabilities: Dict[str, float] = Field(..., description="Probability simplex over UNKNOWN, TRUE, FALSE, CONFLICT")


class ProofItem(BaseModel):
    entity: str
    state: str
    isEvidence: bool
    explanation: str = Field(..., description="Human-readable explanation of why this belief holds")
    proofChain: Optional[Dict[str, Any]] = Field(None, description="Machine-readable proof tree")


class RuleFiringRecord(BaseModel):
    source: str
    target: str
    rule_type: int
    formula: str
    antecedentBelief: str
    consequentProduced: str
    gate: float


class RuleBlockedRecord(BaseModel):
    source: str
    target: str
    rule_type: int
    formula: str
    requiredBelief: str
    actualBelief: str
    gate: float
    reason: str


class TraceIteration(BaseModel):
    iteration: int
    beliefChanges: List[Dict[str, Any]]
    rulesFired: List[RuleFiringRecord]
    rulesBlocked: List[RuleBlockedRecord]


class ReasonResponse(BaseModel):
    beliefs: List[BeliefItem]
    iterations: int = Field(..., description="Number of recurrent iterations until convergence")
    fixedPointReached: bool = Field(..., description="True if belief states reached a monotonic fixed point")
    proofs: List[ProofItem]
    trace: Optional[List[TraceIteration]] = None


# =========================================================================
# Solve Endpoint Models (Convenience End-to-End)
# =========================================================================

class SolveRequest(BaseModel):
    text: Union[str, List[str]] = Field(
        ...,
        description="Natural language scenario text",
        examples=[[
            "The coolant pump is not running.",
            "If the coolant pump is not running, coolant does not circulate.",
            "If coolant does not circulate, reactor temperature rises."
        ]]
    )
    candidates: Optional[List[str]] = Field(
        None,
        description="Optional list of query propositions to focus on",
        examples=[["coolant circulating", "reactor temperature rises"]]
    )
    steps: int = Field(16, description="Maximum recurrent inference iterations T", examples=[16])
    includeTrace: bool = Field(True, description="Whether to include step-by-step debug traces", examples=[True])


class SolveResponse(BaseModel):
    graph: CompileResponse
    beliefs: List[BeliefItem]
    iterations: int
    fixedPointReached: bool
    proofs: List[ProofItem]
    trace: Optional[List[TraceIteration]] = None


# =========================================================================
# Swagger Example Payloads
# =========================================================================

EXAMPLE_SCENARIOS = {
    "1_positive_chain": {
        "summary": "1. Positive Implication Chain (A -> B -> C)",
        "description": "Direct positive forward deduction. All rules fire in succession.",
        "value": {
            "text": [
                "A is active.",
                "If A is active, B is active.",
                "If B is active, C is active."
            ],
            "includeTrace": True,
            "steps": 8
        }
    },
    "2_unknown_blocked": {
        "summary": "2. UNKNOWN (Rule Blocked by Belief Gating)",
        "description": "The antecedent condition is FALSE, so rule (pump -> coolant) is strictly blocked and does NOT conclude coolant is false. Coolant remains UNKNOWN.",
        "value": {
            "text": [
                "The pump is not running.",
                "If the pump is running, coolant circulates."
            ],
            "includeTrace": True,
            "steps": 8
        }
    },
    "3_signed_reasoning": {
        "summary": "3. Signed Reasoning (~pump -> ~coolant, ~coolant -> temp)",
        "description": "Multi-hop signed reasoning where negative states formally activate downstream signed rules.",
        "value": {
            "text": [
                "The coolant pump is not running.",
                "If the coolant pump is not running, coolant does not circulate.",
                "If coolant does not circulate, reactor temperature rises."
            ],
            "includeTrace": True,
            "steps": 8
        }
    },
    "4_conflict": {
        "summary": "4. Conflict (Contradictory Telemetry)",
        "description": "Two contradictory observations for the same proposition produce a CONFLICT belief state.",
        "value": {
            "text": [
                "Sensor A reports the valve is open.",
                "Sensor B reports the valve is closed."
            ],
            "includeTrace": True,
            "steps": 8
        }
    },
    "5_depth_8_chain": {
        "summary": "5. Longer Chain (Depth 8 Iterative Extrapolation)",
        "description": "An 8-hop implication chain demonstrating multi-step iterative convergence up to T=8.",
        "value": {
            "text": [
                "Stage 1 is operational.",
                "If Stage 1 is operational, Stage 2 is operational.",
                "If Stage 2 is operational, Stage 3 is operational.",
                "If Stage 3 is operational, Stage 4 is operational.",
                "If Stage 4 is operational, Stage 5 is operational.",
                "If Stage 5 is operational, Stage 6 is operational.",
                "If Stage 6 is operational, Stage 7 is operational.",
                "If Stage 7 is operational, Stage 8 is operational."
            ],
            "includeTrace": True,
            "steps": 16
        }
    }
}
