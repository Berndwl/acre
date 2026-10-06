"""
ACRE-RW: Provider B — Static Repository Analysis.
Extracts candidate fault locations and dependency hypotheses from AST, imports, and call relationships.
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
from src.acre.realworld.observations import SoftwareObservation, ObservationType
from src.acre.realworld.repository.graph import RepositoryGraph, NodeType, RelationType


class StaticAnalysisHypothesisProvider(RealWorldHypothesisProvider):
    """
    Static code analysis provider extracting structural hypotheses.
    """

    @property
    def name(self) -> str:
        return "STATIC"

    def propose(
        self,
        issue_description: str,
        observations: List[SoftwareObservation],
        repo_graph: Optional[RepositoryGraph] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SoftwareHypothesis]:
        hypotheses: List[SoftwareHypothesis] = []
        if not repo_graph:
            return hypotheses

        # 1. Identify failing test subjects from observations
        failing_tests = [
            obs.subject for obs in observations
            if obs.observation_type == ObservationType.TEST_RESULT and obs.value == "FAIL"
        ]

        # 2. Trace from failing test nodes to imported/called implementation symbols
        candidate_symbols = []
        for test_subj in failing_tests:
            for node in repo_graph.nodes.values():
                if node.node_type == NodeType.TEST and (test_subj in node.id or test_subj in (node.file_path or "")):
                    # Find dependencies of this test
                    for neighbor in repo_graph.neighbors(node.id, direction="out"):
                        if neighbor.node_type in (NodeType.FUNCTION, NodeType.CLASS, NodeType.FILE):
                            candidate_symbols.append(neighbor)

        # 3. If no failing tests observed yet, inspect symbols mentioned in issue description
        if not candidate_symbols:
            desc_words = set(issue_description.replace(".", " ").replace("(", " ").split())
            for node in repo_graph.nodes.values():
                if node.name in desc_words and node.node_type in (NodeType.FUNCTION, NodeType.CLASS, NodeType.FILE):
                    candidate_symbols.append(node)

        # Propose hypotheses for top structural candidates
        seen_targets = set()
        for sym in candidate_symbols[:5]:
            t_key = (sym.file_path, sym.name)
            if t_key in seen_targets:
                continue
            seen_targets.add(t_key)

            hypotheses.append(SoftwareHypothesis(
                statement=f"Structural fault or contract violation in symbol {sym.name} ({sym.file_path}).",
                type=HypothesisType.FAULT_LOCATION,
                subjects=[sym.name],
                provider=self.name,
                creation_reason=f"Static dependency trace from test/issue to symbol {sym.id}.",
                status=EpistemicStatus.HYPOTHESIZED,
                exploration_priority=ProposalPriority.HIGH if failing_tests else ProposalPriority.MEDIUM,
                assessment=MultiDimensionalAssessment(
                    proposal_priority=ProposalPriority.HIGH if failing_tests else ProposalPriority.MEDIUM,
                ),
                provenance={"source": "ast_dependency_walker", "node_id": sym.id},
                target_file=sym.file_path,
                target_symbol=sym.name,
            ))

        return hypotheses
