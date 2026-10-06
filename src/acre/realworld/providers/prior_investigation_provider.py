"""
ACRE-RW: Provider E — Retrieval from Prior Investigations.
Retrieves past resolved incidents, validated mechanics, and root causes to hypothesize analogous patterns.

Invariant:
    Retrieved knowledge retains provenance back to the originating investigation session.
"""

from __future__ import annotations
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


class PriorInvestigationHypothesisProvider(RealWorldHypothesisProvider):
    """
    Hypothesis provider searching past investigation records for structural analogs.
    """

    def __init__(self, incident_archive: Optional[List[Dict[str, Any]]] = None):
        self.incident_archive = incident_archive or []

    @property
    def name(self) -> str:
        return "PRIOR_INVESTIGATION"

    def record_resolved_investigation(
        self,
        session_id: str,
        issue_pattern: str,
        root_cause_type: HypothesisType,
        statement: str,
        target_file: Optional[str] = None,
        target_symbol: Optional[str] = None,
    ):
        self.incident_archive.append({
            "session_id": session_id,
            "issue_pattern": issue_pattern.lower(),
            "root_cause_type": root_cause_type,
            "statement": statement,
            "target_file": target_file,
            "target_symbol": target_symbol,
        })

    def propose(
        self,
        issue_description: str,
        observations: List[SoftwareObservation],
        repo_graph: Optional[RepositoryGraph] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SoftwareHypothesis]:
        hypotheses: List[SoftwareHypothesis] = []
        issue_lower = issue_description.lower()

        for record in self.incident_archive:
            # Check overlap between issue description and past incident pattern
            pattern = record["issue_pattern"]
            words = [w for w in pattern.split() if len(w) > 3]
            match_score = sum(1 for w in words if w in issue_lower)

            if match_score >= 1 or pattern in issue_lower:
                hypotheses.append(SoftwareHypothesis(
                    statement=f"Analogous to prior incident {record['session_id']}: {record['statement']}",
                    type=record["root_cause_type"],
                    subjects=[record["target_symbol"] or record["target_file"] or "subsystem"],
                    provider=self.name,
                    creation_reason=f"Pattern similarity match with past investigation session {record['session_id']}",
                    status=EpistemicStatus.HYPOTHESIZED,
                    exploration_priority=ProposalPriority.MEDIUM,
                    assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.MEDIUM),
                    provenance={
                        "prior_session_id": record["session_id"],
                        "retrieval_mode": "analogous_incident_match",
                    },
                    target_file=record.get("target_file"),
                    target_symbol=record.get("target_symbol"),
                ))

        return hypotheses[:3]
