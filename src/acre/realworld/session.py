"""
ACRE-RW: Real-World Software Investigation Session & Coding Agent Package.
Coordinates the active investigation loop:
    Issue -> Telemetry -> Subsystem Retrieval (N <= 25) -> Hypothesis Ensemble ->
    Predictive Model -> VOI Action Selection -> Sandbox Execution ->
    Prediction Verification -> Epistemic Updates -> Monitor -> Root-Cause Localization ->
    Investigation Report & Coding Agent Package.
"""

from __future__ import annotations
import uuid
import time
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field

from src.acre.core.statuses import EpistemicStatus, ProposalPriority
from src.acre.realworld.observations import SoftwareObservation, ObservationType
from src.acre.realworld.hypotheses import (
    SoftwareHypothesis,
    HypothesisPool,
    HypothesisType,
    MultiDimensionalAssessment,
)
from src.acre.realworld.predictions import (
    Prediction,
    PredictiveWorldModel,
    PredictionMismatchRecord,
)
from src.acre.realworld.experiments.models import DiagnosticExperiment, ExperimentActionType
from src.acre.realworld.experiments.sandbox import ExecutionSandbox
from src.acre.realworld.repository.graph import RepositoryGraph, NodeType
from src.acre.realworld.repository.adapter import RepositoryAdapter
from src.acre.realworld.providers.base import RealWorldHypothesisProvider
from src.acre.realworld.providers.llm_provider import LLMHypothesisProvider
from src.acre.realworld.providers.static_analysis_provider import StaticAnalysisHypothesisProvider
from src.acre.realworld.providers.runtime_provider import RuntimeEvidenceHypothesisProvider
from src.acre.realworld.providers.git_provider import GitHistoryHypothesisProvider
from src.acre.realworld.providers.prior_investigation_provider import PriorInvestigationHypothesisProvider
from src.acre.realworld.monitor import HypothesisSpaceMonitor, HypothesisSpaceInadequateEvent
from src.acre.realworld.voi.planner import RealWorldVoiPlanner
from src.acre.realworld.skills.contract import SkillContract
from src.acre.realworld.skills.composition import SkillComposer


@dataclass
class InvestigationPackage:
    """
    Machine-readable handoff bundle for a downstream coding agent.
    Separates INVESTIGATE from FIX.
    """
    session_id: str
    issue_summary: str
    reproduction_command: Optional[str]
    candidate_root_cause: str
    candidate_type: str
    relevant_files: List[str]
    relevant_symbols: List[str]
    supporting_evidence: List[Dict[str, Any]]
    counter_evidence: List[Dict[str, Any]]
    known_constraints: List[str]
    failed_approaches: List[str]
    tests_to_preserve: List[str]
    remaining_uncertainty: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "issue_summary": self.issue_summary,
            "reproduction_command": self.reproduction_command,
            "candidate_root_cause": self.candidate_root_cause,
            "candidate_type": self.candidate_type,
            "relevant_files": self.relevant_files,
            "relevant_symbols": self.relevant_symbols,
            "supporting_evidence": self.supporting_evidence,
            "counter_evidence": self.counter_evidence,
            "known_constraints": self.known_constraints,
            "failed_approaches": self.failed_approaches,
            "tests_to_preserve": self.tests_to_preserve,
            "remaining_uncertainty": self.remaining_uncertainty,
        }


class InvestigationSession:
    """
    Primary real-world investigation session.
    Operates on a repository, runs safe experiments in sandbox, and refines hypotheses.
    """

    def __init__(
        self,
        session_id: str,
        repository_path: str,
        issue_description: str,
        base_revision: str = "HEAD",
        goal: str = "Localize root-cause fault",
        max_steps: int = 10,
        active_context_limit: int = 25,
        sandbox: Optional[ExecutionSandbox] = None,
        lookahead_depth: int = 1,
    ):
        self.session_id = session_id
        self.repository_path = repository_path
        self.issue_description = issue_description
        self.base_revision = base_revision
        self.goal = goal
        self.max_steps = max_steps
        self.active_context_limit = active_context_limit
        self.step = 0
        self.is_finished = False

        # Subsystems
        self.adapter = RepositoryAdapter(repository_path)
        self.sandbox = sandbox or ExecutionSandbox(repository_path)
        self.hypothesis_pool = HypothesisPool()
        self.predictive_model = PredictiveWorldModel()
        self.monitor = HypothesisSpaceMonitor()
        self.voi_planner = RealWorldVoiPlanner(lookahead_depth=lookahead_depth)
        self.skill_composer = SkillComposer()

        # Providers ensemble
        self.providers: List[RealWorldHypothesisProvider] = [
            LLMHypothesisProvider(),
            StaticAnalysisHypothesisProvider(),
            RuntimeEvidenceHypothesisProvider(),
            GitHistoryHypothesisProvider(self.adapter),
            PriorInvestigationHypothesisProvider(),
        ]

        # Working State
        self.observations: List[SoftwareObservation] = []
        self.events: List[Dict[str, Any]] = []
        self.experiments_performed: List[DiagnosticExperiment] = []
        self.active_context: List[str] = [] # Micro-world bounded to <= 25 items
        self.model_mismatches: List[PredictionMismatchRecord] = []
        self.inadequacy_events: List[HypothesisSpaceInadequateEvent] = []
        self.skills_used: List[SkillContract] = []
        self.artifacts: Dict[str, Any] = {}
        self.final_report: Optional[Dict[str, Any]] = None

        # Metrics
        self.llm_call_count = 0
        self.tool_call_count = 0
        self.start_time = time.time()
        self.duration_seconds = 0.0

    def ingest_initial_observation(self, obs: SoftwareObservation):
        """Ingests baseline telemetry or initial failing test outcome."""
        self.observations.append(obs)
        self.events.append({
            "step": self.step,
            "type": "INITIAL_OBSERVATION",
            "observation_id": obs.id,
            "subject": obs.subject,
            "value": obs.value,
        })
        self._update_active_context()

    def _update_active_context(self):
        """
        Maintains bounded local investigation micro-world (target N <= 25 items).
        Includes top hypotheses, failing tests, most relevant symbols, and recent observations.
        """
        items: List[str] = [f"ISSUE: {self.issue_description[:80]}"]
        
        # Recent observations
        for obs in self.observations[-5:]:
            items.append(f"OBS: {obs.subject} -> {obs.value}")
        
        # Top active hypotheses
        ranked_hyp = self.hypothesis_pool.rank_for_investigation()
        for hyp in ranked_hyp[:10]:
            items.append(f"HYP[{hyp.exploration_priority.value}]: {hyp.statement[:60]}")
            if hyp.target_file:
                items.append(f"FILE: {hyp.target_file}")
            if hyp.target_symbol:
                items.append(f"SYM: {hyp.target_symbol}")

        # Enforce strict bound N <= 25 items
        self.active_context = items[:self.active_context_limit]

    def generate_candidate_hypotheses(self):
        """Polls the multi-provider ensemble to populate the HypothesisPool."""
        for provider in self.providers:
            if provider.name == "LLM":
                self.llm_call_count += 1

            new_candidates = provider.propose(
                issue_description=self.issue_description,
                observations=self.observations,
                repo_graph=self.adapter.graph,
                context={"active_context": self.active_context},
            )

            for cand in new_candidates:
                self.hypothesis_pool.add_or_merge(cand)

        self._update_active_context()

    def generate_candidate_experiments(self) -> List[DiagnosticExperiment]:
        """
        Generates candidate diagnostic experiments capable of distinguishing active hypotheses.
        """
        experiments: List[DiagnosticExperiment] = []
        active_hyp = self.hypothesis_pool.active_hypotheses()
        
        # 1. Test running experiments
        for h in active_hyp:
            if h.target_symbol and "test" not in h.target_symbol.lower():
                exp = DiagnosticExperiment(
                    description=f"Run test suite targeting symbol {h.target_symbol}",
                    action_type=ExperimentActionType.RUN_TEST,
                    target=h.target_file or "tests",
                    parameters={"symbol": h.target_symbol},
                    hypotheses_distinguished=[h.id],
                    predicted_outcomes={h.id: {"status": "FAIL"}},
                    cost=1.0,
                )
                experiments.append(exp)

            if h.type == HypothesisType.CACHE_BEHAVIOR:
                exp = DiagnosticExperiment(
                    description="Run test with cache disabled to verify cache key collision",
                    action_type=ExperimentActionType.DISABLE_CACHE,
                    target="PricingCache",
                    parameters={"cache_flag": "ENABLE_CACHE"},
                    hypotheses_distinguished=[h.id],
                    predicted_outcomes={h.id: {"status": "PASS"}},
                    cost=1.2,
                )
                experiments.append(exp)

            if h.type == HypothesisType.CONFIGURATION_CAUSE:
                exp = DiagnosticExperiment(
                    description="Toggle routing feature flag in sandbox",
                    action_type=ExperimentActionType.TOGGLE_FEATURE_FLAG,
                    target="FEATURE_V2",
                    parameters={"flag": "FEATURE_V2", "value": "0"},
                    hypotheses_distinguished=[h.id],
                    predicted_outcomes={h.id: {"status": "PASS"}},
                    cost=1.1,
                )
                experiments.append(exp)

            if h.type == HypothesisType.REGRESSION_CAUSE:
                exp = DiagnosticExperiment(
                    description=f"Inspect git diff against base revision {self.base_revision}",
                    action_type=ExperimentActionType.COMPARE_REVISIONS,
                    target=self.base_revision,
                    parameters={"rev_a": self.base_revision, "rev_b": "HEAD"},
                    hypotheses_distinguished=[h.id],
                    cost=0.5,
                )
                experiments.append(exp)

        # De-duplicate candidate experiments by description
        seen_desc = set()
        deduped = []
        for e in experiments:
            if e.description not in seen_desc:
                seen_desc.add(e.description)
                deduped.append(e)

        return deduped

    def run_step(self) -> Dict[str, Any]:
        """
        Executes one complete investigation step.
        """
        self.step += 1
        step_log: Dict[str, Any] = {"step": self.step}

        # 1. Propose / refresh hypotheses
        self.generate_candidate_hypotheses()

        # 2. Generate candidate experiments
        candidate_exps = self.generate_candidate_experiments()

        # 3. Select experiment using VOI
        selected_exp, voi_evals = self.voi_planner.select_experiment(
            candidate_exps, self.hypothesis_pool
        )

        step_log["voi_evaluations"] = [ev.to_dict() for ev in voi_evals]

        if not selected_exp:
            step_log["action"] = "NO_VALID_ACTION"
            self.is_finished = True
            return step_log

        # 4. Formulate testable predictions before action execution
        active_hyp = self.hypothesis_pool.active_hypotheses()
        for h in active_hyp:
            if h.id in selected_exp.hypotheses_distinguished:
                pred = Prediction(
                    hypothesis_id=h.id,
                    experiment_id=selected_exp.id,
                    statement=f"If {h.id} is true, action will produce predicted outcome.",
                    predicted_outcome=selected_exp.predicted_outcomes.get(h.id, {"status": "PASS"}),
                    outcome_if_false={"status": "FAIL"},
                )
                self.predictive_model.register_prediction(pred)

        # 5. Execute experiment safely in sandbox
        self.tool_call_count += 1
        self.experiments_performed.append(selected_exp)
        obs_list = self.sandbox.execute(selected_exp, step=self.step)
        
        # Ingest new observations
        for obs in obs_list:
            self.observations.append(obs)

        # 6. Evaluate predictions vs actual observations
        recent_mismatches = []
        for obs in obs_list:
            mismatches = self.predictive_model.evaluate_observation(selected_exp.id, obs)
            for m in mismatches:
                self.model_mismatches.append(m)
                recent_mismatches.append(m)
                # Contradict affected hypothesis
                hyp = self.hypothesis_pool.get(m.hypothesis_id)
                if hyp:
                    hyp.add_counter_evidence(obs.id, is_conclusive=True)

            # Confirm matching hypotheses
            for pred in self.predictive_model.predictions.values():
                if pred.experiment_id == selected_exp.id and pred.status.value == "CONFIRMED":
                    h_confirmed = self.hypothesis_pool.get(pred.hypothesis_id)
                    if h_confirmed:
                        is_interv = selected_exp.action_type in (
                            ExperimentActionType.DISABLE_CACHE,
                            ExperimentActionType.TOGGLE_FEATURE_FLAG,
                            ExperimentActionType.RUN_TEST_WITH_INPUT,
                        )
                        h_confirmed.add_supporting_evidence(obs.id, is_intervention=is_interv)

        # 7. Check Unknown-Unknown Monitor
        last_ig = voi_evals[0].expected_info_gain if voi_evals else 0.0
        inadeq_evt = self.monitor.check_status(
            hypothesis_pool=self.hypothesis_pool,
            recent_mismatches=recent_mismatches,
            last_info_gain=last_ig,
            step=self.step,
        )
        if inadeq_evt:
            self.inadequacy_events.append(inadeq_evt)
            step_log["unknown_unknown_alert"] = inadeq_evt.to_dict()

        # Update context
        self._update_active_context()

        # Check termination condition
        top_hyp = self.hypothesis_pool.rank_for_investigation()
        if top_hyp and top_hyp[0].status == EpistemicStatus.CAUSALLY_SUPPORTED:
            self.is_finished = True
        elif self.step >= self.max_steps:
            self.is_finished = True

        step_log["selected_experiment"] = selected_exp.to_dict()
        step_log["active_hypotheses_count"] = len(self.hypothesis_pool.active_hypotheses())
        step_log["is_finished"] = self.is_finished
        return step_log

    def run_to_completion(self) -> Dict[str, Any]:
        """Runs the investigation until completion or step budget exhaustion."""
        while not self.is_finished and self.step < self.max_steps:
            self.run_step()
        
        self.duration_seconds = time.time() - self.start_time
        self.final_report = self.generate_investigation_report()
        return self.final_report

    def generate_investigation_report(self) -> Dict[str, Any]:
        """
        Produces the 16-section structured investigation report.
        """
        ranked = self.hypothesis_pool.rank_for_investigation()
        root_cause = ranked[0] if ranked else None
        alternatives = ranked[1:4] if len(ranked) > 1 else []

        likely_files = list(set([h.target_file for h in ranked if h.target_file]))
        likely_symbols = list(set([h.target_symbol for h in ranked if h.target_symbol]))

        report = {
            "PROBLEM": self.issue_description,
            "WHAT_WAS_OBSERVED": [obs.to_dict() for obs in self.observations],
            "CURRENT_ROOT_CAUSE_HYPOTHESIS": root_cause.to_dict() if root_cause else "UNRESOLVED",
            "SUPPORTING_EVIDENCE": root_cause.supporting_evidence if root_cause else [],
            "COUNTEREVIDENCE": root_cause.counter_evidence if root_cause else [],
            "ALTERNATIVE_HYPOTHESES": [h.to_dict() for h in alternatives],
            "EXPERIMENTS_PERFORMED": [e.to_dict() for e in self.experiments_performed],
            "KEY_PREDICTIONS": [p.to_dict() for p in self.predictive_model.predictions.values()],
            "PREDICTION_MISMATCHES": [m.to_dict() for m in self.model_mismatches],
            "LIKELY_FILES": likely_files,
            "LIKELY_SYMBOLS": likely_symbols,
            "MINIMAL_REPRODUCTION": f"pytest {likely_files[0]}" if likely_files else "pytest tests/",
            "REUSABLE_KNOWLEDGE_LEARNED": [f"Validated {h.type.value} behavior on {h.subjects}" for h in ranked if h.status == EpistemicStatus.CAUSALLY_SUPPORTED],
            "SKILLS_CREATED_OR_REUSED": [s.to_dict() for s in self.skills_used],
            "REMAINING_UNCERTAINTY": "LOW" if root_cause and root_cause.status == EpistemicStatus.CAUSALLY_SUPPORTED else "MEDIUM",
            "PROVENANCE": {
                "session_id": self.session_id,
                "base_revision": self.base_revision,
                "llm_calls": self.llm_call_count,
                "tool_calls": self.tool_call_count,
                "duration_s": round(self.duration_seconds, 2),
            },
        }
        return report

    def create_investigation_package(self) -> InvestigationPackage:
        """
        Creates machine-readable InvestigationPackage for downstream coding agent handoff.
        """
        ranked = self.hypothesis_pool.rank_for_investigation()
        root_cause = ranked[0] if ranked else None

        likely_files = list(set([h.target_file for h in ranked if h.target_file]))
        likely_symbols = list(set([h.target_symbol for h in ranked if h.target_symbol]))

        supp_ev = [
            obs.to_dict() for obs in self.observations
            if root_cause and obs.id in root_cause.supporting_evidence
        ]
        count_ev = [
            obs.to_dict() for obs in self.observations
            if root_cause and obs.id in root_cause.counter_evidence
        ]

        return InvestigationPackage(
            session_id=self.session_id,
            issue_summary=self.issue_description,
            reproduction_command=f"pytest {likely_files[0]}" if likely_files else "pytest -q",
            candidate_root_cause=root_cause.statement if root_cause else "Unknown anomaly",
            candidate_type=root_cause.type.value if root_cause else "UNKNOWN_MECHANISM",
            relevant_files=likely_files,
            relevant_symbols=likely_symbols,
            supporting_evidence=supp_ev,
            counter_evidence=count_ev,
            known_constraints=["Preserve backward compatibility", "Do not break existing tenant isolation"],
            failed_approaches=[m.explanation for m in self.model_mismatches],
            tests_to_preserve=["test_existing_pricing", "test_base_checkout"],
            remaining_uncertainty="LOW" if root_cause and root_cause.status == EpistemicStatus.CAUSALLY_SUPPORTED else "HIGH",
        )
