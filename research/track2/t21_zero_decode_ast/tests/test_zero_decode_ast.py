"""Unit and integration verification suite for Track 2: t21_zero_decode_ast.

Tests:
1. Canonical AST JSON serialization (RFC 8785 / JCS key ordering).
2. Exact-Token Longest Common Prefix (LCP) and Token-Healing on branch seams.
3. Prefix-Trie compression, DFS topological ordering, and Terminal Leaf-Elision.
4. 2D Tree-Attention Mask construction (ancestor partial order + topological RoPE sliding window).
5. Shifted parent-logit readout and DC-PMI elimination of boilerplate dilution and BPE split bias.
"""
from __future__ import annotations

import math
from pathlib import Path
import sys
import numpy as np
import pytest

TRACK_DIR = Path(__file__).resolve().parent.parent
if str(TRACK_DIR) not in sys.path:
    sys.path.insert(0, str(TRACK_DIR))

from trie_compiler import (
    build_2d_tree_attention_mask,
    build_compressed_trie,
    canonicalize_json_ast,
    compile_candidates_with_token_healing,
    longest_common_token_prefix,
)
from dc_pmi_calibrator import (
    extract_trie_branch_logprobs,
    score_and_calibrate_candidates,
)


def test_canonical_json_ast_permutation_invariance():
    obj_a = {"b": 2, "a": 1, "nested": {"z": True, "x": "val"}}
    obj_b = {"nested": {"x": "val", "z": True}, "a": 1, "b": 2}
    assert canonicalize_json_ast(obj_a) == canonicalize_json_ast(obj_b)
    assert canonicalize_json_ast(obj_a, schema_key_order=["b", "a", "nested"]).startswith('{"b":2,"a":1')


def test_longest_common_token_prefix_preserves_at_least_one_suffix_token():
    seqs = [
        [10, 20, 30, 40, 106],
        [10, 20, 30, 50, 60, 106],
        [10, 20, 30, 70, 106],
    ]
    prefix, suffixes = longest_common_token_prefix(seqs)
    assert prefix == [10, 20, 30]
    assert suffixes == [[40, 106], [50, 60, 106], [70, 106]]


def test_trie_compression_and_leaf_elision_k32():
    # Construct 32 synthetic 3-slot paths with shared stems and terminal leaf 106 (<turn|>)
    prompt = [2, 105, 200]
    candidates = []
    for fn in [10, 11, 12, 13]:
        for env in [20, 21, 22, 23]:
            for mode in [30, 31]:
                # 7-token suffix per candidate -> 32 * 7 = 224 naive tokens
                candidates.append([fn, 99, env, 98, mode, 97, 106])

    trie = build_compressed_trie(prompt, candidates, enable_leaf_elision=True)
    assert trie.naive_total_tokens == 32 * 7
    assert trie.elided_leaf_count == 32
    # All 32 terminal leaves (106) must be elided (batch_idx == -1)
    for path in trie.candidate_paths:
        leaf_node = trie.nodes[path[-1]]
        assert leaf_node.is_leaf
        assert leaf_node.token_id == 106
        assert leaf_node.batch_idx == -1
        # Its parent must be in the active batch!
        parent_node = trie.nodes[leaf_node.parent_node_idx]
        assert parent_node.batch_idx >= 0

    assert trie.active_batch_size_m == trie.compressed_total_nodes - 32
    assert trie.compression_ratio > 0.50


def test_2d_tree_attention_mask_and_topological_rope_sliding_window():
    # Prompt of length L=600, two branches of length 3 (2 active nodes each after leaf elision)
    prompt = list(range(600))
    cands = [
        [1001, 1002, 106],  # Branch 0
        [2001, 2002, 106],  # Branch 1
    ]
    trie = build_compressed_trie(prompt, cands, enable_leaf_elision=True)
    assert trie.active_batch_size_m == 4

    bool_mask, add_mask, q_pos = build_2d_tree_attention_mask(trie, sliding_window=512)
    assert bool_mask.shape == (4, 604)
    assert add_mask.shape == (4, 604)

    # Check topological positions: Branch 0 has depths 0, 1 -> pos 600, 601; Branch 1 also has depths 0, 1 -> pos 600, 601!
    assert list(q_pos) == [600, 601, 600, 601]

    # Sibling isolation: Branch 1 nodes (indices 2, 3) must NOT attend to Branch 0 nodes (KV indices 600, 601)
    assert not bool_mask[2, 600]
    assert not bool_mask[2, 601]
    assert not bool_mask[3, 600]
    assert not bool_mask[3, 601]
    # Branch 1 depth 1 (index 3) MUST attend to Branch 1 depth 0 (KV index 602) and itself (KV index 603)
    assert bool_mask[3, 602]
    assert bool_mask[3, 603]

    # Sliding window in topological RoPE space (W=512):
    # Node at pos=601 can see prompt tokens with kv_pos >= 601 - 512 = 89, and cannot see kv_pos = 88
    assert not bool_mask[1, 88]
    assert bool_mask[1, 89]
    assert not bool_mask[3, 88]
    assert bool_mask[3, 89]


def test_shifted_logit_readout_and_dc_pmi_calibration():
    # Candidate A splits into 3 tokens (penalized by S_sum), Candidate B is 2 tokens
    prompt = [1, 2]
    cands = [
        [10, 11, 106],  # Cand A (3 tokens)
        [20, 106],      # Cand B (2 tokens)
    ]
    trie = build_compressed_trie(prompt, cands, enable_leaf_elision=True)
    # Active nodes: node(10) at depth 0, node(11) at depth 1, node(20) at depth 0 -> M = 3
    assert trie.active_batch_size_m == 3

    vocab_size = 200
    root_logits = np.zeros(vocab_size, dtype=np.float32)
    root_logits[10] = 4.0
    root_logits[20] = 4.2  # Slightly higher initial token logit for B

    batch_logits = [np.zeros(vocab_size, dtype=np.float32) for _ in range(3)]
    # Locate batch indices
    b_idx_10 = [n.batch_idx for n in trie.active_batch_nodes if n.token_id == 10][0]
    b_idx_11 = [n.batch_idx for n in trie.active_batch_nodes if n.token_id == 11][0]
    b_idx_20 = [n.batch_idx for n in trie.active_batch_nodes if n.token_id == 20][0]

    batch_logits[b_idx_10][11] = 3.5
    batch_logits[b_idx_11][106] = 5.0
    batch_logits[b_idx_20][106] = 5.0

    raw_sums, traces = extract_trie_branch_logprobs(trie, root_logits, batch_logits)
    # Because Cand A sums 3 negative log-probs and Cand B sums 2, raw_sums[0] < raw_sums[1]
    assert raw_sums[0] < raw_sums[1]

    # Suppose under x_null, Cand A has a much lower prior (-12.0) than Cand B (-6.0) due to 3-token BPE split
    null_priors = [raw_sums[0] - 2.5, raw_sums[1] - 0.2]
    scored = score_and_calibrate_candidates(
        candidate_keys=["A", "B"],
        candidate_ids=["long_bpe_action", "short_action"],
        raw_log_likelihoods=raw_sums,
        token_traces=traces,
        null_prior_log_likelihoods=null_priors,
        pmi_alpha=1.0,
        inverse_temp_beta=1.0,
    )
    # Under S_sum, B wins; under DC-PMI, A wins!
    assert scored[1].posterior_prob_sum > scored[0].posterior_prob_sum
    assert scored[0].posterior_prob_dc_pmi > scored[1].posterior_prob_dc_pmi
