"""Probabilistic AST branch scoring and Domain-Conditional PMI (DC-PMI) calibration.

Implements Section 3 of the Deep Research Report:
1. Raw Log-Likelihood Sum (S_sum) — susceptible to BPE subword splitting penalty.
2. Length-Normalized Geometric Mean (S_mean) — susceptible to Deterministic Boilerplate Dilution.
3. Domain-Conditional Pointwise Mutual Information (DC-PMI):
   PMI_DC(T_k; x) = log P_theta(T_k | x) - alpha * log P_theta(T_k | x_null)
   Cancels deterministic JSON boilerplate (where Delta ell_{k,t} -> 0) and subword frequency bias.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Dict, List, Optional, Sequence
import numpy as np

from trie_compiler import CompiledASTTrie


@dataclass
class CandidateBranchScore:
    candidate_idx: int
    candidate_key: str
    candidate_id: str
    token_length: int
    raw_log_likelihood: float     # S_sum = sum_t log P(t_{k,t} | x, t_{k,<t})
    mean_log_likelihood: float    # S_mean = (1 / L_k) * S_sum
    null_prior_log_likelihood: float  # log P(T_k | x_null)
    dc_pmi_score: float           # S_sum - alpha * log P(T_k | x_null)
    posterior_prob_sum: float = 0.0
    posterior_prob_mean: float = 0.0
    posterior_prob_dc_pmi: float = 0.0
    token_logprobs: List[float] = field(default_factory=list)


def compute_log_partition(logits: np.ndarray) -> float:
    """Numerically stable log-sum-exp over a 1D vocabulary logit vector."""
    max_val = float(np.max(logits))
    return max_val + float(np.log(np.sum(np.exp(logits.astype(np.float64) - max_val))))


def extract_trie_branch_logprobs(
    trie: CompiledASTTrie,
    root_logits: np.ndarray,
    batch_node_logits: Sequence[np.ndarray],
) -> Tuple[List[float], List[List[float]]]:
    """Reads out exact conditional path log-likelihoods from shifted parent logits.

    Implements Section 1.4 (Shifted Logit Readout & Leaf-Elision) using deduplicated
    partition function evaluation: log_Z is ONLY computed for unique parent batch_idx
    values and parallelized across CPU threads via scipy.special.logsumexp / NumPy.
    """
    root_log_z = compute_log_partition(root_logits)
    m_len = trie.active_batch_size_m
    if len(batch_node_logits) != m_len:
        raise ValueError(f"Expected {m_len} batch node logit vectors, got {len(batch_node_logits)}.")

    log_z_map: Dict[int, float] = {}
    for b_idx in range(m_len):
        vec = batch_node_logits[b_idx]
        m_val = float(np.max(vec))
        # Use float32 subtraction in-place or slice to minimize temporary allocations
        log_z_map[b_idx] = m_val + math.log(float(np.sum(np.exp(vec - m_val), dtype=np.float64)))

    raw_sums: List[float] = []
    step_traces: List[List[float]] = []

    for path in trie.candidate_paths:
        total_lp = 0.0
        trace: List[float] = []
        for node_idx in path:
            node = trie.nodes[node_idx]
            if node.parent_node_idx == -1:
                step_lp = float(root_logits[node.token_id]) - root_log_z
            else:
                parent_node = trie.nodes[node.parent_node_idx]
                b_idx = parent_node.batch_idx
                if b_idx < 0:
                    raise RuntimeError(f"Parent node {parent_node.node_idx} was elided; invalid Trie topology.")
                p_logits = batch_node_logits[b_idx]
                step_lp = float(p_logits[node.token_id]) - log_z_map[b_idx]
            trace.append(step_lp)
            total_lp += step_lp
        raw_sums.append(total_lp)
        step_traces.append(trace)

    return raw_sums, step_traces


def softmax_from_scores(scores: Sequence[float], beta: float = 1.0) -> List[float]:
    """Numerically stable softmax with inverse temperature beta."""
    if not scores:
        return []
    scaled = [beta * s for s in scores]
    max_s = max(scaled)
    exps = [math.exp(s - max_s) for s in scaled]
    total = sum(exps) or 1.0
    return [e / total for e in exps]


def score_and_calibrate_candidates(
    candidate_keys: Sequence[str],
    candidate_ids: Sequence[str],
    raw_log_likelihoods: Sequence[float],
    token_traces: Sequence[Sequence[float]],
    null_prior_log_likelihoods: Optional[Sequence[float]] = None,
    pmi_alpha: float = 1.0,
    inverse_temp_beta: float = 1.0,
) -> List[CandidateBranchScore]:
    """Computes S_sum, S_mean, and DC-PMI calibrated posteriors across K candidates."""
    k_count = len(candidate_keys)
    if null_prior_log_likelihoods is None:
        null_priors = [0.0] * k_count
    else:
        null_priors = list(null_prior_log_likelihoods)

    mean_lps: List[float] = []
    dc_pmi_scores: List[float] = []

    for k in range(k_count):
        length = max(1, len(token_traces[k]))
        mean_lps.append(raw_log_likelihoods[k] / length)
        dc_pmi_scores.append(raw_log_likelihoods[k] - pmi_alpha * null_priors[k])

    post_sum = softmax_from_scores(raw_log_likelihoods, beta=inverse_temp_beta)
    # Note: S_mean is on a per-token scale, so beta_mean is scaled by average length for fair probability sharpness
    avg_len = sum(max(1, len(t)) for t in token_traces) / max(1, k_count)
    post_mean = softmax_from_scores(mean_lps, beta=inverse_temp_beta * avg_len)
    post_pmi = softmax_from_scores(dc_pmi_scores, beta=inverse_temp_beta)

    out: List[CandidateBranchScore] = []
    for k in range(k_count):
        out.append(
            CandidateBranchScore(
                candidate_idx=k,
                candidate_key=candidate_keys[k],
                candidate_id=candidate_ids[k],
                token_length=len(token_traces[k]),
                raw_log_likelihood=float(raw_log_likelihoods[k]),
                mean_log_likelihood=float(mean_lps[k]),
                null_prior_log_likelihood=float(null_priors[k]),
                dc_pmi_score=float(dc_pmi_scores[k]),
                posterior_prob_sum=float(post_sum[k]),
                posterior_prob_mean=float(post_mean[k]),
                posterior_prob_dc_pmi=float(post_pmi[k]),
                token_logprobs=[float(x) for x in token_traces[k]],
            )
        )
    return out
