"""
ACRE-RW: Provider D — Git / Change History.
Inspects recent commits, changed files, and revision diffs to identify candidate regression causes.

Epistemic Guardrail:
    Temporal proximity is a heuristic, NEVER proof.
    A commit being recent does not make it the root cause without empirical corroboration.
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
from src.acre.realworld.repository.adapter import RepositoryAdapter


class GitHistoryHypothesisProvider(RealWorldHypothesisProvider):
    """
    Hypothesis provider leveraging git commit history and recent diffs.
    """

    def __init__(self, repo_adapter: Optional[RepositoryAdapter] = None):
        self.repo_adapter = repo_adapter

    @property
    def name(self) -> str:
        return "GIT"

    def propose(
        self,
        issue_description: str,
        observations: List[SoftwareObservation],
        repo_graph: Optional[RepositoryGraph] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SoftwareHypothesis]:
        hypotheses: List[SoftwareHypothesis] = []
        if not self.repo_adapter:
            return hypotheses

        # 1. Inspect recent commits
        recent_commits = self.repo_adapter.get_recent_commits(n=3)
        for commit in recent_commits:
            for changed_f in commit.changed_files:
                if changed_f.endswith((".py", ".js", ".ts", ".go")):
                    hypotheses.append(SoftwareHypothesis(
                        statement=f"Recent commit {commit.hash[:7]} introduced regression in {changed_f}: '{commit.message}'.",
                        type=HypothesisType.REGRESSION_CAUSE,
                        subjects=[changed_f, commit.hash[:7]],
                        provider=self.name,
                        creation_reason=f"Recently modified in commit {commit.hash[:7]} ({commit.author})",
                        status=EpistemicStatus.HYPOTHESIZED,
                        exploration_priority=ProposalPriority.MEDIUM,
                        assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.MEDIUM),
                        provenance={
                            "commit_hash": commit.hash,
                            "commit_msg": commit.message,
                            "heuristic": "recent_change_proximity",
                        },
                        target_file=changed_f,
                    ))

        return hypotheses[:5]
