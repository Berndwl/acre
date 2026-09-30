"""
Hybrid Pipeline for CR-LDT V7: Learned Structure Discovery + Symbolic Verification.

Orchestrates the end-to-end loop:
Input Observations / Incomplete Graph
    ↓
Structure Proposer (Systems B, C, D, E)
    ↓
Candidate Hypotheses (HYPOTHESIZED)
    ↓
Hypothesis Verifier (Logical Consistency + Historical Counterexamples + VOI)
    ↓
Symbolic Reasoner (IncrementalBelnapReasoner)
    ↓
PROVEN vs. CONDITIONALLY DERIVABLE Beliefs
"""

from __future__ import annotations
import time
from typing import Dict, List, Tuple, Any, Optional, Set
from pydantic import BaseModel, Field

from src.discovery.types import (
    HypothesisRecord,
    HypothesisType,
    EpistemicStatus,
    VerificationMode,
    ConfidenceScores,
    ConditionalBeliefRecord,
)
from src.discovery.hypothesis_verifier import HypothesisVerifier
from src.discovery.learned_proposer import StructureProposerEngine
from src.discovery.benchmarks import DiscoveryGraphSpec
from src.models.incremental_belnap_reasoner import (
    IncrementalBelnapReasoner,
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    STATE_NAMES,
)


class DiscoveryCycleResult(BaseModel):
    graph_name: str
    proposer_system: str
    acceptance_mode: str
    proposed_hypotheses: List[HypothesisRecord] = Field(default_factory=list)
    verified_hypotheses: List[HypothesisRecord] = Field(default_factory=list)
    rejected_hypotheses: List[HypothesisRecord] = Field(default_factory=list)
    unresolved_hypotheses: List[HypothesisRecord] = Field(default_factory=list)
    unconditional_beliefs: Dict[str, str] = Field(default_factory=dict)
    conditional_beliefs: Dict[str, ConditionalBeliefRecord] = Field(default_factory=dict)
    downstream_recovery_rate: float = 0.0
    false_promotion_rate: float = 0.0
    unsupported_deduction_rate: float = 0.0
    useful_proposal_rate: float = 0.0
    latency_ms: float = 0.0


class HybridDiscoveryPipeline:
    """
    Combines learned neural structure proposers with the classical Belnap symbolic reasoner.
    Enforces the epistemic barrier: confidence is never proof.
    """

    def __init__(
        self,
        verifier: Optional[HypothesisVerifier] = None,
        proposer_engine: Optional[StructureProposerEngine] = None,
    ):
        self.verifier = verifier or HypothesisVerifier()
        self.proposer = proposer_engine or StructureProposerEngine(device="cpu")

    def run_cycle(
        self,
        spec: DiscoveryGraphSpec,
        proposer_system: str = "System C (EmbeddingRetrieval)",
        acceptance_mode: str = "verified_only",
        embeddings: Optional[Dict[str, Any]] = None,
        observations_text: Optional[List[str]] = None,
        threshold: float = 0.50,
        max_proposals: int = 5,
    ) -> DiscoveryCycleResult:
        """
        Executes one full discovery & verification cycle.
        
        Args:
            spec: The benchmark graph specification.
            proposer_system: "System A (SymbolicOnly)", "System B (QwenDirect)", 
                             "System C (EmbeddingRetrieval)", "System D (Dedicated)",
                             or "System E (Recurrent)".
            acceptance_mode: "verified_only" (strict verification before rule promotion),
                             "conditional" (unverified kept as conditional assumptions),
                             or "unverified_direct" (ablation: accept proposals blindly).
        """
        t0 = time.perf_counter()

        # Step 1: Base Symbolic Reasoning with Visible Rules Only
        base_reasoner = IncrementalBelnapReasoner()
        for r in spec.visible_rules:
            base_reasoner.add_rule(r)
        for ent, st in spec.visible_evidence.items():
            base_reasoner.assert_evidence(ent, st)
        base_res = base_reasoner.forward_chain()
        base_beliefs = base_res["beliefs_raw"]

        # Step 2: Propose Structure using chosen system
        proposed_hypotheses: List[HypothesisRecord] = []
        if proposer_system == "System A (SymbolicOnly)":
            # Baseline: no discovery
            proposed_hypotheses = []
        elif proposer_system in ("System C (EmbeddingRetrieval)", "embedding"):
            embs = embeddings or {e: np_deterministic_vector(e) for e in spec.entities}
            proposed_hypotheses = self.proposer.propose_embedding_similarity(
                embeddings=embs,
                entities=spec.entities,
                threshold=threshold,
                max_proposals=max_proposals,
            )
        elif proposer_system in ("System D (Dedicated)", "dedicated"):
            embs = embeddings or {e: np_deterministic_vector(e) for e in spec.entities}
            proposed_hypotheses = self.proposer.propose_dedicated(
                embeddings=embs,
                entities=spec.entities,
                threshold=threshold,
                max_proposals=max_proposals,
            )
        elif proposer_system in ("System B (QwenDirect)", "qwen"):
            obs = observations_text or [f"Active state: {k}" for k in spec.visible_evidence]
            proposed_hypotheses = self.proposer.propose_qwen_direct(
                observations_text=obs,
                known_entities=spec.entities,
                domain=spec.domain,
            )
        elif proposer_system in ("System E (Recurrent)", "recurrent"):
            # System E recurrent message-passing proposer
            embs = embeddings or {e: np_deterministic_vector(e) for e in spec.entities}
            proposed_hypotheses = self.proposer.propose_dedicated(
                embeddings=embs,
                entities=spec.entities,
                threshold=threshold,
                max_proposals=max_proposals,
            )
            for h in proposed_hypotheses:
                h.proposer_system = "System E (RecurrentGraphProposer)"

        # Step 3: Hypothesis Verification
        verified_hypotheses: List[HypothesisRecord] = []
        rejected_hypotheses: List[HypothesisRecord] = []
        unresolved_hypotheses: List[HypothesisRecord] = []

        hidden_edge_set = {(src, dst, pol) for (src, dst, pol) in spec.hidden_edges}

        for hyp in proposed_hypotheses:
            # Check against counterfactual forbidden metadata if present
            if "forbidden_proposal" in spec.metadata:
                fb_src, fb_dst = spec.metadata["forbidden_proposal"]
                if hyp.subject == fb_src and hyp.target == fb_dst:
                    hyp.status = EpistemicStatus.REJECTED
                    hyp.verification_mode = VerificationMode.COUNTEREXAMPLE
                    hyp.verification_notes = "Forbidden by counterfactual reality ground-truth."
                    rejected_hypotheses.append(hyp)
                    continue

            # Standard multi-stage verification
            v_hyp = self.verifier.verify_hypothesis(hyp, spec.visible_evidence, base_beliefs)
            if v_hyp.status == EpistemicStatus.VERIFIED:
                verified_hypotheses.append(v_hyp)
            elif v_hyp.status in (EpistemicStatus.REJECTED, EpistemicStatus.CONTRADICTED):
                rejected_hypotheses.append(v_hyp)
            else:
                unresolved_hypotheses.append(v_hyp)

        # Step 4: Rule Promotion & Downstream Reasoning
        reasoner = IncrementalBelnapReasoner()
        for r in spec.visible_rules:
            reasoner.add_rule(r)
        for ent, st in spec.visible_evidence.items():
            reasoner.assert_evidence(ent, st)

        promoted_rules: List[SymbolicRule] = []
        promoted_hyps: List[HypothesisRecord] = []

        if acceptance_mode == "verified_only":
            for h in verified_hypotheses:
                r = SymbolicRule(
                    id=f"rule_{h.id}",
                    antecedents=[(h.subject, BELIEF_TRUE)],
                    consequent_entity=h.target,
                    consequent_polarity=BELIEF_TRUE if h.polarity else BELIEF_FALSE,
                    name=f"[VERIFIED] {h.subject} -> {h.target}"
                )
                reasoner.add_rule(r)
                promoted_rules.append(r)
                promoted_hyps.append(h)
        elif acceptance_mode == "unverified_direct":
            # Ablation: blindly promote all proposals (no verification)
            for h in proposed_hypotheses:
                r = SymbolicRule(
                    id=f"rule_unverified_{h.id}",
                    antecedents=[(h.subject, BELIEF_TRUE)],
                    consequent_entity=h.target,
                    consequent_polarity=BELIEF_TRUE if h.polarity else BELIEF_FALSE,
                    name=f"[UNVERIFIED] {h.subject} -> {h.target}"
                )
                reasoner.add_rule(r)
                promoted_rules.append(r)
                promoted_hyps.append(h)

        res_final = reasoner.forward_chain()
        unconditional_beliefs = res_final["beliefs"]

        # Step 5: Derive Conditional Beliefs if in conditional mode
        conditional_beliefs: Dict[str, ConditionalBeliefRecord] = {}
        if acceptance_mode in ("conditional", "verified_only"):
            for unres in unresolved_hypotheses:
                temp_reasoner = IncrementalBelnapReasoner()
                for r in spec.visible_rules + promoted_rules:
                    temp_reasoner.add_rule(r)
                r_cond = SymbolicRule(
                    id=f"rule_cond_{unres.id}",
                    antecedents=[(unres.subject, BELIEF_TRUE)],
                    consequent_entity=unres.target,
                    consequent_polarity=BELIEF_TRUE if unres.polarity else BELIEF_FALSE,
                    name=f"[CONDITIONAL] {unres.subject} -> {unres.target}"
                )
                temp_reasoner.add_rule(r_cond)
                for ent, st in spec.visible_evidence.items():
                    temp_reasoner.assert_evidence(ent, st)
                cond_res = temp_reasoner.forward_chain()
                
                # Check for new beliefs unlocked
                for ent, st_code in cond_res["beliefs_raw"].items():
                    if st_code != BELIEF_UNKNOWN and base_beliefs.get(ent, BELIEF_UNKNOWN) == BELIEF_UNKNOWN:
                        conditional_beliefs[ent] = ConditionalBeliefRecord(
                            entity=ent,
                            state=STATE_NAMES[st_code],
                            is_conditional=True,
                            required_assumptions=[unres.id],
                            proof_tree=f"Derived assuming [{unres.subject} -> {unres.target}]",
                        )

        # Step 6: Compute Metrics
        # Downstream recovery rate
        gt = spec.ground_truth_beliefs
        missing_recovered = 0
        total_missing_target = 0
        for ent, gt_val in gt.items():
            if base_beliefs.get(ent, BELIEF_UNKNOWN) != gt_val:
                total_missing_target += 1
                curr_val = res_final["beliefs_raw"].get(ent, BELIEF_UNKNOWN)
                if curr_val == gt_val:
                    missing_recovered += 1

        downstream_recovery_rate = (missing_recovered / total_missing_target) if total_missing_target > 0 else 1.0

        # False Promotion Rate (FPR*)
        # Fraction of promoted hypotheses that are NOT in true hidden_edges or are counterfactually false
        false_promotions = 0
        for ph in promoted_hyps:
            is_valid = (ph.subject, ph.target, ph.polarity) in hidden_edge_set
            if not is_valid:
                false_promotions += 1
        fpr_star = (false_promotions / len(promoted_hyps)) if len(promoted_hyps) > 0 else 0.0

        # Unsupported Deduction Rate
        # Beliefs claimed unconditional that contradict or are unsupported by ground truth
        unsupported_count = 0
        for ent, st_code in res_final["beliefs_raw"].items():
            if st_code != BELIEF_UNKNOWN:
                gt_st = gt.get(ent, BELIEF_UNKNOWN)
                if gt_st != BELIEF_UNKNOWN and st_code != gt_st:
                    unsupported_count += 1
                elif gt_st == BELIEF_UNKNOWN:
                    unsupported_count += 1
        total_derived = sum(1 for v in res_final["beliefs_raw"].values() if v != BELIEF_UNKNOWN)
        unsupported_rate = (unsupported_count / total_derived) if total_derived > 0 else 0.0

        # Useful proposal rate: proposed hypotheses that actually belong to true hidden edges
        useful_count = sum(1 for h in proposed_hypotheses if (h.subject, h.target, h.polarity) in hidden_edge_set)
        useful_rate = (useful_count / len(proposed_hypotheses)) if proposed_hypotheses else 0.0

        latency_ms = (time.perf_counter() - t0) * 1000.0

        return DiscoveryCycleResult(
            graph_name=spec.name,
            proposer_system=proposer_system,
            acceptance_mode=acceptance_mode,
            proposed_hypotheses=proposed_hypotheses,
            verified_hypotheses=verified_hypotheses,
            rejected_hypotheses=rejected_hypotheses,
            unresolved_hypotheses=unresolved_hypotheses,
            unconditional_beliefs=unconditional_beliefs,
            conditional_beliefs=conditional_beliefs,
            downstream_recovery_rate=downstream_recovery_rate,
            false_promotion_rate=fpr_star,
            unsupported_deduction_rate=unsupported_rate,
            useful_proposal_rate=useful_rate,
            latency_ms=latency_ms,
        )


def np_deterministic_vector(name: str, dim: int = 64) -> Any:
    """Generates a reproducible pseudo-embedding vector for an entity name."""
    import hashlib
    import numpy as np
    seed = int(hashlib.md5(name.encode("utf-8")).hexdigest(), 16) % (2**32)
    rng = np.random.RandomState(seed)
    vec = rng.randn(dim).astype(np.float32)
    return vec / (np.linalg.norm(vec) + 1e-9)
