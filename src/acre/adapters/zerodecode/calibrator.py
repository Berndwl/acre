"""Probabilistic AST branch scoring and Domain-Conditional PMI (DC-PMI) calibration.

Implements:
1. Raw Log-Likelihood Sum (S_sum).
2. Length-Normalized Geometric Mean (S_mean).
3. Domain-Conditional Pointwise Mutual Information (DC-PMI):
   PMI_DC(T_k; x) = log P_theta(T_k | x) - alpha * log P_theta(T_k | x_null)
   Cancels deterministic JSON boilerplate and subword frequency bias.
4. Conformal Prediction Set generation: C_alpha(x) = { T_k : sum_{i <= k} P(T_i | x) <= 1 - alpha + p_k }
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np

from src.acre.adapters.zerodecode.contracts import ZeroDecodeScoreDetail
from src.acre.adapters.zerodecode.trie import CompiledASTTrie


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

    Uses deduplicated partition function evaluation: log_Z is only computed for unique parent nodes.
    """
    root_log_z = compute_log_partition(root_logits)
    m_len = trie.active_batch_size_m
    if len(batch_node_logits) != m_len:
        raise ValueError(
            f"Expected {m_len} batch node logit vectors, got {len(batch_node_logits)}."
        )

    log_z_map: Dict[int, float] = {}
    for b_idx in range(m_len):
        vec = batch_node_logits[b_idx]
        m_val = float(np.max(vec))
        log_z_map[b_idx] = m_val + math.log(
            float(np.sum(np.exp(vec - m_val), dtype=np.float64))
        )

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
                    raise RuntimeError(
                        f"Parent node {parent_node.node_idx} was elided; invalid Trie topology."
                    )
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
    trie: CompiledASTTrie,
    candidate_ids: Sequence[str],
    root_logits: np.ndarray,
    batch_node_logits: Sequence[np.ndarray],
    null_prior_logprobs: Optional[Sequence[float]] = None,
    alpha_pmi: float = 1.0,
    conformal_alpha: float = 0.10,
    temperature: float = 1.0,
) -> Dict[str, ZeroDecodeScoreDetail]:
    """Scores candidate branches using DC-PMI and computes calibrated conformal prediction sets."""
    k_candidates = len(trie.candidate_paths)
    if len(candidate_ids) != k_candidates:
        raise ValueError(f"Mismatch: {k_candidates} candidates in trie, {len(candidate_ids)} IDs provided.")

    raw_sums, _ = extract_trie_branch_logprobs(trie, root_logits, batch_node_logits)

    if null_prior_logprobs is not None:
        if len(null_prior_logprobs) != k_candidates:
            raise ValueError(
                f"Expected {k_candidates} null prior logprobs, got {len(null_prior_logprobs)}."
            )
        priors = list(null_prior_logprobs)
    else:
        # Default baseline prior under uniform / empty context: -length * ln(vocab_size)
        # This guarantees neutral/boilerplate tokens contribute ~0 to DC-PMI when no cached prior is supplied
        vocab_size = float(root_logits.shape[0])
        log_v = math.log(max(2.0, vocab_size))
        priors = [-len(trie.candidate_paths[k]) * log_v for k in range(k_candidates)]

    mean_scores = []
    dc_pmi_scores = []
    token_lengths = []

    for k in range(k_candidates):
        length = len(trie.candidate_paths[k])
        token_lengths.append(length)
        mean_scores.append(raw_sums[k] / max(1, length))
        dc_pmi_scores.append(raw_sums[k] - (alpha_pmi * priors[k]))

    posteriors = softmax_from_scores(dc_pmi_scores, beta=1.0 / max(1e-4, temperature))

    # Conformal prediction set selection (greedy cumulative probability threshold 1 - alpha)
    indexed = sorted(range(k_candidates), key=lambda i: posteriors[i], reverse=True)
    cum_prob = 0.0
    in_set = [False] * k_candidates
    for idx in indexed:
        in_set[idx] = True
        cum_prob += posteriors[idx]
        if cum_prob >= (1.0 - conformal_alpha):
            break

    details: Dict[str, ZeroDecodeScoreDetail] = {}
    for k in range(k_candidates):
        cid = candidate_ids[k]
        details[cid] = ZeroDecodeScoreDetail(
            candidate_id=cid,
            token_length=token_lengths[k],
            raw_log_likelihood=raw_sums[k],
            mean_log_likelihood=mean_scores[k],
            null_prior_log_likelihood=priors[k],
            dc_pmi_score=dc_pmi_scores[k],
            posterior_probability=posteriors[k],
            in_prediction_set=in_set[k],
        )

    return details
