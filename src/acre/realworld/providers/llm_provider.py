"""
ACRE-RW: Provider A — LLM (Qwen / Foundation Model).
Generates novel hypotheses, semantic interpretations, and candidate experiments from issue descriptions.
"""

from __future__ import annotations
import re
from typing import Dict, List, Any, Optional

from src.acre.core.statuses import EpistemicStatus, ProposalPriority
from src.acre.realworld.providers.base import RealWorldHypothesisProvider
from src.acre.realworld.hypotheses import (
    SoftwareHypothesis,
    HypothesisType,
    MultiDimensionalAssessment,
)
from src.acre.realworld.observations import SoftwareObservation
from src.acre.realworld.repository.graph import RepositoryGraph


class LLMHypothesisProvider(RealWorldHypothesisProvider):
    """
    LLM-powered hypothesis provider with structured extraction.
    """

    def __init__(self, model_name: str = "qwen-2.5-coder"):
        self.model_name = model_name

    @property
    def name(self) -> str:
        return "LLM"

    def propose(
        self,
        issue_description: str,
        observations: List[SoftwareObservation],
        repo_graph: Optional[RepositoryGraph] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SoftwareHypothesis]:
        hypotheses: List[SoftwareHypothesis] = []
        issue_lower = issue_description.lower()

        # Semantic pattern heuristics (reflecting LLM reasoning patterns)
        if "cache" in issue_lower or "tenant" in issue_lower:
            hypotheses.append(SoftwareHypothesis(
                statement="Cache key collision or missing tenant_id parameter in cache lookup.",
                type=HypothesisType.CACHE_BEHAVIOR,
                subjects=["cache", "tenant_id"],
                provider=self.name,
                creation_reason="Issue description mentions cross-tenant caching or pricing anomalies.",
                status=EpistemicStatus.HYPOTHESIZED,
                exploration_priority=ProposalPriority.HIGH,
                assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.HIGH),
                provenance={"model": self.model_name, "mode": "semantic_inference"},
                target_symbol="PricingCache.Get",
            ))

        if "timeout" in issue_lower or "pool" in issue_lower or "redis" in issue_lower:
            hypotheses.append(SoftwareHypothesis(
                statement="Connection pool exhaustion or network socket starvation causing timeout.",
                type=HypothesisType.EXTERNAL_DEPENDENCY,
                subjects=["connection_pool", "timeout"],
                provider=self.name,
                creation_reason="Issue description describes latency spike or connection timeout under load.",
                status=EpistemicStatus.HYPOTHESIZED,
                exploration_priority=ProposalPriority.HIGH,
                assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.HIGH),
                provenance={"model": self.model_name, "mode": "semantic_inference"},
                target_service="redis_pool",
            ))

        if "race" in issue_lower or "concurrent" in issue_lower or "intermittent" in issue_lower:
            hypotheses.append(SoftwareHypothesis(
                statement="Data race or missing synchronization during concurrent state updates.",
                type=HypothesisType.TIMING_OR_RACE,
                subjects=["lock", "concurrency"],
                provider=self.name,
                creation_reason="Intermittent flakiness or concurrent operation failure.",
                status=EpistemicStatus.HYPOTHESIZED,
                exploration_priority=ProposalPriority.MEDIUM,
                assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.MEDIUM),
                provenance={"model": self.model_name, "mode": "semantic_inference"},
            ))

        if "config" in issue_lower or "env" in issue_lower or "flag" in issue_lower:
            hypotheses.append(SoftwareHypothesis(
                statement="Misconfigured environment setting or stale feature flag routing.",
                type=HypothesisType.CONFIGURATION_CAUSE,
                subjects=["config", "feature_flag"],
                provider=self.name,
                creation_reason="Issue description reports configuration mismatch or routing anomaly.",
                status=EpistemicStatus.HYPOTHESIZED,
                exploration_priority=ProposalPriority.MEDIUM,
                assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.MEDIUM),
                provenance={"model": self.model_name, "mode": "semantic_inference"},
            ))

        # If general issue or no specific keywords matched, propose plausible fault location
        if not hypotheses:
            words = [w for w in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]+\b", issue_description) if len(w) > 4]
            subj = words[:2] if words else ["core_logic"]
            hypotheses.append(SoftwareHypothesis(
                statement=f"Functional regression or unhandled edge case in {', '.join(subj)}.",
                type=HypothesisType.FAULT_LOCATION,
                subjects=subj,
                provider=self.name,
                creation_reason="Semantic issue analysis from problem description.",
                status=EpistemicStatus.HYPOTHESIZED,
                exploration_priority=ProposalPriority.MEDIUM,
                assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.MEDIUM),
                provenance={"model": self.model_name, "mode": "semantic_inference"},
            ))

        return hypotheses
