"""
ACRE-RW: Software Investigator Coordinator.
Manages white-box vs black-box modes, and semantic vs anonymized evaluation modes.
"""

from __future__ import annotations
import uuid
from typing import Dict, List, Any, Optional

from src.acre.realworld.session import InvestigationSession, InvestigationPackage
from src.acre.realworld.observations import SoftwareObservation, ObservationType


class SoftwareInvestigator:
    """
    High-level orchestrator for investigating real software systems.
    """

    def __init__(
        self,
        mode: str = "white_box",          # white_box vs black_box
        anonymize_identifiers: bool = False, # semantic vs anonymized mode
        lookahead_depth: int = 2,
    ):
        self.mode = mode
        self.anonymize_identifiers = anonymize_identifiers
        self.lookahead_depth = lookahead_depth
        self.anonymization_map: Dict[str, str] = {}
        self.reverse_anonymization_map: Dict[str, str] = {}

    def _anonymize_text(self, text: str) -> str:
        if not self.anonymize_identifiers:
            return text
        # Simple anonymization of key terms
        terms = ["PricingCache", "tenant_id", "feature_flag", "redis_pool"]
        for i, term in enumerate(terms):
            anon = f"sym_{i+10}"
            self.anonymization_map[term] = anon
            self.reverse_anonymization_map[anon] = term
            text = text.replace(term, anon)
        return text

    def create_session(
        self,
        repository_path: str,
        issue_description: str,
        base_revision: str = "HEAD",
        session_id: Optional[str] = None,
    ) -> InvestigationSession:
        sid = session_id or f"inv_{uuid.uuid4().hex[:8]}"
        processed_issue = self._anonymize_text(issue_description)

        session = InvestigationSession(
            session_id=sid,
            repository_path=repository_path,
            issue_description=processed_issue,
            base_revision=base_revision,
            lookahead_depth=self.lookahead_depth,
        )

        # In black-box mode, disable AST-based static analysis provider
        if self.mode == "black_box":
            session.providers = [p for p in session.providers if p.name != "STATIC"]

        return session

    def investigate(
        self,
        repository_path: str,
        issue_description: str,
        initial_failing_test: Optional[str] = None,
        base_revision: str = "HEAD",
    ) -> Tuple[Dict[str, Any], InvestigationPackage]:
        session = self.create_session(repository_path, issue_description, base_revision)

        if initial_failing_test:
            obs = SoftwareObservation(
                observation_type=ObservationType.TEST_RESULT,
                source="initial_check",
                subject=initial_failing_test,
                value="FAIL",
                details={"output_snippet": f"Test {initial_failing_test} failed on baseline revision."},
            )
            session.ingest_initial_observation(obs)

        report = session.run_to_completion()
        package = session.create_investigation_package()
        return report, package
