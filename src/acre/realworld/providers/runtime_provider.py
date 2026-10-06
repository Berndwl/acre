"""
ACRE-RW: Provider C — Runtime Evidence.
Extracts candidate hypotheses directly from stack traces, error logs, and execution telemetry.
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
from src.acre.realworld.observations import (
    SoftwareObservation,
    ObservationType,
    TraceSpanObservation,
)
from src.acre.realworld.repository.graph import RepositoryGraph


class RuntimeEvidenceHypothesisProvider(RealWorldHypothesisProvider):
    """
    Hypothesis provider translating runtime crashes, errors, and traces into candidate explanations.
    """

    @property
    def name(self) -> str:
        return "RUNTIME"

    def propose(
        self,
        issue_description: str,
        observations: List[SoftwareObservation],
        repo_graph: Optional[RepositoryGraph] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SoftwareHypothesis]:
        hypotheses: List[SoftwareHypothesis] = []

        for obs in observations:
            # 1. Inspect Stack Traces and Exceptions
            if obs.observation_type in (ObservationType.STACK_TRACE, ObservationType.EXCEPTION):
                val_str = str(obs.value)
                # Extract file and line matches e.g. File "...", line 123, in func_name
                matches = re.findall(r'File "([^"]+)", line (\d+), in (\w+)', val_str)
                if matches:
                    fpath, lineno, fn_name = matches[-1] # Target nearest frame to crash
                    hypotheses.append(SoftwareHypothesis(
                        statement=f"Runtime exception in {fn_name} at {fpath}:{lineno}.",
                        type=HypothesisType.FAULT_LOCATION,
                        subjects=[fn_name, fpath],
                        provider=self.name,
                        creation_reason=f"Extracted from bottom of runtime stack trace in observation {obs.id}.",
                        supporting_evidence=[obs.id],
                        status=EpistemicStatus.HYPOTHESIZED,
                        exploration_priority=ProposalPriority.HIGH,
                        assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.HIGH),
                        provenance={"observation_id": obs.id, "line": lineno},
                        target_file=fpath,
                        target_symbol=fn_name,
                    ))

            # 2. Inspect Failing Test Results
            elif obs.observation_type == ObservationType.TEST_RESULT and obs.value == "FAIL":
                snippet = obs.details.get("output_snippet", "")
                assertion_match = re.search(r"AssertionError: (.+)", snippet)
                err_text = assertion_match.group(1) if assertion_match else "Assertion failed"
                hypotheses.append(SoftwareHypothesis(
                    statement=f"Test assertion failure in {obs.subject}: {err_text}.",
                    type=HypothesisType.BEHAVIORAL_RULE,
                    subjects=[obs.subject],
                    provider=self.name,
                    creation_reason=f"Direct test failure observation {obs.id}.",
                    supporting_evidence=[obs.id],
                    status=EpistemicStatus.HYPOTHESIZED,
                    exploration_priority=ProposalPriority.HIGH,
                    assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.HIGH),
                    provenance={"observation_id": obs.id},
                    target_symbol=obs.subject,
                ))

            # 3. Inspect Trace Spans with Errors
            elif obs.observation_type == ObservationType.TRACE_SPAN:
                if isinstance(obs, TraceSpanObservation) and obs.status_code == "ERROR":
                    hypotheses.append(SoftwareHypothesis(
                        statement=f"Service span error in {obs.service_name}::{obs.operation_name}: {obs.error_message or 'latency/failure'}.",
                        type=HypothesisType.EXTERNAL_DEPENDENCY,
                        subjects=[obs.service_name, obs.operation_name],
                        provider=self.name,
                        creation_reason=f"OpenTelemetry error span detected in trace {obs.trace_id}.",
                        supporting_evidence=[obs.id],
                        status=EpistemicStatus.HYPOTHESIZED,
                        exploration_priority=ProposalPriority.HIGH,
                        assessment=MultiDimensionalAssessment(proposal_priority=ProposalPriority.HIGH),
                        provenance={"trace_id": obs.trace_id, "span_id": obs.span_id},
                        target_service=obs.service_name,
                        target_symbol=obs.operation_name,
                    ))

        return hypotheses
