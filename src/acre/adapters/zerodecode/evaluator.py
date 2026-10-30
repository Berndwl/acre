"""ACRE Adapters: Zero-Decode - High-Level AST Evaluator & Governance Router.

Orchestrates:
1. Canonical JSON AST serialization and Prefix-Trie compilation with terminal leaf elision.
2. Single-pass evaluation of K candidate tool-calls / AST branches.
3. Domain-Conditional PMI calibration with boilerplate cancellation.
4. Conformal Risk Control tripartite decision routing (EXECUTE, CLARIFY, ESCALATE).
"""

from __future__ import annotations

import math
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import numpy as np

from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.adapters.zerodecode.calibrator import score_and_calibrate_candidates
from src.acre.adapters.zerodecode.contracts import (
    ZeroDecodeCandidate,
    ZeroDecodeDiagnosticState,
    ZeroDecodeInferenceResult,
    ZeroDecodeScoreDetail,
)
from src.acre.adapters.zerodecode.trie import (
    CompiledASTTrie,
    canonicalize_json_ast,
    compile_candidates_with_token_healing,
)
from src.acre.core.statuses import EpistemicStatus


def _default_simple_tokenizer(text: str) -> List[int]:
    """Fallback deterministic byte-level tokenizer when no local LLM tokenizer is supplied."""
    return list(text.encode("utf-8"))


class ZeroDecodeASTEvaluator:
    """High-level evaluator for multi-candidate structured AST actions in 0 decode steps."""

    def __init__(
        self,
        tokenizer: Optional[Callable[[str], List[int]]] = None,
        alpha_pmi: float = 1.0,
        conformal_alpha: float = 0.10,
        confidence_floor: float = 0.40,
        execute_threshold: float = 0.70,
        terminal_token_id: int = 106,  # <turn|> in Gemma 4
        enable_leaf_elision: bool = True,
        min_candidate_mass: Optional[float] = None,
        abstain_candidate_id: Optional[str] = None,
    ) -> None:
        """
        Args:
            tokenizer: Callable converting string to list of int token IDs.
            alpha_pmi: Domain-Conditional PMI prior subtraction weight (default 1.0).
            conformal_alpha: Error tolerance for conformal prediction set (default 0.10 -> 90% coverage).
            confidence_floor: Minimum posterior probability required for any autonomous action.
            execute_threshold: Minimum posterior probability required for direct EXECUTE.
            terminal_token_id: Special token marking end-of-turn / leaf.
            enable_leaf_elision: Whether to elide terminal leaves to save final LM-head projection.
            min_candidate_mass: Decline (NO_FIT_ESCALATE) when the model puts less than this total
                probability on the real candidates. The posterior is renormalised over candidates, so
                without this a request that fits no tool still gets a confident pick. Requires
                root_logits over the full vocabulary (or with a bucket for the remaining mass).
            abstain_candidate_id: Candidate that stands for "none of these fits"; when it wins, decline.
        """
        self.tokenizer = tokenizer if tokenizer is not None else _default_simple_tokenizer
        self.alpha_pmi = float(alpha_pmi)
        self.conformal_alpha = float(conformal_alpha)
        self.confidence_floor = float(confidence_floor)
        self.execute_threshold = float(execute_threshold)
        self.terminal_token_id = int(terminal_token_id)
        self.enable_leaf_elision = bool(enable_leaf_elision)
        self.min_candidate_mass = None if min_candidate_mass is None else float(min_candidate_mass)
        self.abstain_candidate_id = abstain_candidate_id

    def prepare_trie(
        self,
        prompt_text: str,
        candidates: Sequence[ZeroDecodeCandidate],
    ) -> Tuple[CompiledASTTrie, List[str], List[Dict[str, Any]]]:
        """
        Serializes candidates to canonical JSON and compiles the shared Prefix-Trie.
        """
        prompt_tokens = self.tokenizer(prompt_text)
        cand_tokens_list: List[List[int]] = []
        cand_ids: List[str] = []
        cand_payloads: List[Dict[str, Any]] = []

        for cand in candidates:
            cand_ids.append(cand.candidate_id)
            cand_payloads.append(cand.payload)
            if cand.tokens is not None:
                toks = list(cand.tokens)
            else:
                canon_str = canonicalize_json_ast(
                    cand.payload, schema_key_order=cand.schema_order
                )
                toks = self.tokenizer(canon_str)
            # Ensure terminal token is appended
            if not toks or toks[-1] != self.terminal_token_id:
                toks.append(self.terminal_token_id)
            cand_tokens_list.append(toks)

        trie, _ = compile_candidates_with_token_healing(
            prompt_tokens,
            cand_tokens_list,
            enable_leaf_elision=self.enable_leaf_elision,
        )
        return trie, cand_ids, cand_payloads

    def evaluate_logits(
        self,
        prompt_text: str,
        candidates: Sequence[ZeroDecodeCandidate],
        root_logits: np.ndarray,
        batch_node_logits: Sequence[np.ndarray],
        null_prior_logprobs: Optional[Sequence[float]] = None,
        temperature: float = 1.0,
        shared_prefix_logprob: float = 0.0,
    ) -> ZeroDecodeInferenceResult:
        """
        Evaluates pre-computed or mock logits from a single prefill pass over the AST Prefix-Trie.

        Token healing moves the tokens all candidates share into the prompt, so root_logits must be
        the distribution after that shared prefix. Its own log-probability is invisible here; pass it
        as shared_prefix_logprob so candidate_mass (and the min_candidate_mass check) includes it.
        With a single candidate the whole candidate is shared, and this is the only place its
        probability enters.
        """
        t_start = time.perf_counter()
        trie, cand_ids, cand_payloads = self.prepare_trie(prompt_text, candidates)

        score_details = score_and_calibrate_candidates(
            trie=trie,
            candidate_ids=cand_ids,
            root_logits=root_logits,
            batch_node_logits=batch_node_logits,
            null_prior_logprobs=null_prior_logprobs,
            alpha_pmi=self.alpha_pmi,
            conformal_alpha=self.conformal_alpha,
            temperature=temperature,
        )

        # Select top candidate
        top_cid = max(cand_ids, key=lambda cid: score_details[cid].posterior_probability)
        top_detail = score_details[top_cid]
        top_prob = top_detail.posterior_probability
        top_payload = cand_payloads[cand_ids.index(top_cid)]

        prediction_set = [
            cid for cid in cand_ids if score_details[cid].in_prediction_set
        ]

        real_ids = [cid for cid in cand_ids if cid != self.abstain_candidate_id]
        real_lls = [score_details[cid].raw_log_likelihood for cid in real_ids]
        top_ll = max(real_lls) if real_lls else 0.0
        candidate_mass = (
            math.exp(shared_prefix_logprob + top_ll + math.log(sum(math.exp(ll - top_ll) for ll in real_lls)))
            if real_lls else 0.0
        )

        # Tripartite ACRE Decision Governance, preceded by the no-fit check
        if top_cid == self.abstain_candidate_id or (
            self.min_candidate_mass is not None and candidate_mass < self.min_candidate_mass
        ):
            action = VisualPolicyAction.ESCALATE
            epistemic = EpistemicStatus.REJECTED
            diag_state = ZeroDecodeDiagnosticState.NO_FIT_ESCALATE
            reason = (
                f"abstain candidate {top_cid} selected" if top_cid == self.abstain_candidate_id
                else f"candidate mass {candidate_mass:.3f} below {self.min_candidate_mass:.3f}"
            )
            explanation = f"No-fit ESCALATE: {reason}. No candidate is executed."
        elif len(prediction_set) == 1 and top_prob >= self.execute_threshold:
            action = VisualPolicyAction.EXECUTE
            epistemic = EpistemicStatus.LOGICALLY_PROVEN
            diag_state = ZeroDecodeDiagnosticState.SINGLETON_EXECUTE
            explanation = (
                f"Singleton EXECUTE: {top_cid} selected with calibrated posterior {top_prob:.3f} "
                f"(threshold: {self.execute_threshold:.2f}, set size: 1)."
            )
        elif len(prediction_set) > 1 and top_prob >= self.confidence_floor:
            action = VisualPolicyAction.CLARIFY
            epistemic = EpistemicStatus.UNRESOLVED
            diag_state = ZeroDecodeDiagnosticState.AMBIGUOUS_CLARIFY
            explanation = (
                f"Ambiguous CLARIFY: prediction set contains {len(prediction_set)} plausible candidates "
                f"({', '.join(prediction_set[:3])}...). Secondary disambiguation required."
            )
        else:
            action = VisualPolicyAction.ESCALATE
            epistemic = EpistemicStatus.REJECTED
            diag_state = ZeroDecodeDiagnosticState.OOD_ESCALATE
            explanation = (
                f"Out-of-Distribution ESCALATE: top posterior {top_prob:.3f} below floor "
                f"{self.confidence_floor:.2f} or empty set. Routing to human review."
            )

        elapsed_ms = (time.perf_counter() - t_start) * 1000.0

        return ZeroDecodeInferenceResult(
            selected_candidate_id=top_cid,
            selected_payload=top_payload,
            posterior_probability=top_prob,
            conformal_prediction_set=prediction_set,
            policy_action=action,
            epistemic_status=epistemic,
            diagnostic_state=diag_state,
            scores=score_details,
            naive_total_tokens=trie.naive_total_tokens,
            evaluated_node_count=trie.active_batch_size_m,
            elided_leaf_count=trie.elided_leaf_count,
            compression_ratio=trie.compression_ratio,
            latency_ms=elapsed_ms,
            explanation=explanation,
            candidate_mass=candidate_mass,
        )
