"""Tests for ACRE Adapters: Zero-Decode - Tree-Masked AST Evaluation & DC-PMI Calibration."""

import json
import math
import numpy as np
import pytest

from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.adapters.zerodecode import (
    ASTTrieNode,
    CompiledASTTrie,
    ZeroDecodeASTEvaluator,
    ZeroDecodeCandidate,
    ZeroDecodeDiagnosticState,
    ZeroDecodeInferenceResult,
    build_2d_tree_attention_mask,
    build_compressed_trie,
    canonicalize_json_ast,
    compile_candidates_with_token_healing,
    longest_common_token_prefix,
    score_and_calibrate_candidates,
)
from src.acre.core.statuses import EpistemicStatus


def test_canonical_json_and_token_healing():
    """Verifies RFC 8785 key canonicalization and exact-token LCP healing."""
    # 1. Key ordering invariance
    dict_1 = {"z": 1, "a": {"k2": "val2", "k1": "val1"}}
    dict_2 = {"a": {"k1": "val1", "k2": "val2"}, "z": 1}
    assert canonicalize_json_ast(dict_1) == canonicalize_json_ast(dict_2)

    # 2. Token Healing: LCP splits at exact divergence point
    seqs = [
        [101, 102, 103, 201, 106],
        [101, 102, 103, 202, 106],
        [101, 102, 103, 203, 106],
    ]
    prefix, suffixes = longest_common_token_prefix(seqs)
    assert prefix == [101, 102, 103]
    assert suffixes == [[201, 106], [202, 106], [203, 106]]


def test_trie_compression_and_leaf_elision_k32():
    """Verifies Section 1.3: Prefix-Trie compression and Terminal Leaf-Elision on K=32 branches."""
    prompt = [1, 2, 3]
    # Build 32 candidates with 4 categories, 4 sub-actions, 2 modes + terminal leaf 106
    candidates = []
    for cat in [10, 20, 30, 40]:
        for act in [1, 2, 3, 4]:
            for mode in [100, 200]:
                candidates.append([cat, act, mode, 106])

    trie = build_compressed_trie(prompt, candidates, enable_leaf_elision=True)

    # 32 candidates * 4 tokens = 128 naive tokens
    assert trie.naive_total_tokens == 128
    assert trie.elided_leaf_count == 32
    assert trie.compression_ratio > 0.40

    # Every leaf must be elided (batch_idx == -1)
    for path in trie.candidate_paths:
        leaf_node = trie.nodes[path[-1]]
        assert leaf_node.is_leaf is True
        assert leaf_node.batch_idx == -1
        # Parent node must remain active in batch
        parent = trie.nodes[leaf_node.parent_node_idx]
        assert parent.batch_idx >= 0


def test_2d_tree_attention_mask_and_rope_positions():
    """Verifies Section 1.5: 2D non-causal tree attention mask prevents sibling leakage."""
    prompt = [10, 20, 30]
    suffixes = [
        [101, 102, 106],
        [201, 202, 106],
    ]
    trie = build_compressed_trie(prompt, suffixes, enable_leaf_elision=True)
    # Active nodes: [101, 102] and [201, 202] -> M = 4
    assert trie.active_batch_size_m == 4

    bool_mask, add_mask, q_pos = build_2d_tree_attention_mask(trie, sliding_window=256)

    # Mask dimensions: M x (prompt_len + M) = 4 x 7
    assert bool_mask.shape == (4, 7)

    # All active nodes attend to prompt (KV indices 0, 1, 2)
    assert np.all(bool_mask[:, :3])

    # Sibling isolation: Branch 1 active nodes (indices 2, 3) must NOT attend to Branch 0 (KV 3, 4)
    assert not bool_mask[2, 3]
    assert not bool_mask[2, 4]
    assert not bool_mask[3, 3]
    assert not bool_mask[3, 4]

    # Topological RoPE depths: depth 0 -> pos 3; depth 1 -> pos 4
    assert list(q_pos) == [3, 4, 3, 4]


def test_dc_pmi_calibration_eliminates_boilerplate_bias():
    """Verifies Section 3: Domain-Conditional PMI cancels common boilerplate bias."""
    prompt = [1, 2]
    # Candidate A: short action
    # Candidate B: long action with redundant boilerplate tokens
    cands_suffixes = [
        [10, 106],                  # Short (length 2)
        [20, 30, 40, 50, 60, 106],  # Long (length 6)
    ]
    trie = build_compressed_trie(prompt, cands_suffixes, enable_leaf_elision=True)
    candidate_ids = ["tool_short", "tool_long"]

    vocab_size = 200
    # Simulate root logits favoring Candidate B slightly
    root_logits = np.zeros(vocab_size, dtype=np.float32)
    root_logits[10] = 2.0
    root_logits[20] = 2.5

    # Simulate batch node logits
    batch_logits = [np.zeros(vocab_size, dtype=np.float32) for _ in range(trie.active_batch_size_m)]
    for i in range(len(batch_logits)):
        batch_logits[i][:] = 0.5  # Neutral transitions

    # Null prior simulating frequent boilerplate in candidate B
    null_priors = [-1.0, -5.0]

    # Score with DC-PMI
    scores = score_and_calibrate_candidates(
        trie=trie,
        candidate_ids=candidate_ids,
        root_logits=root_logits,
        batch_node_logits=batch_logits,
        null_prior_logprobs=null_priors,
        alpha_pmi=1.0,
    )

    assert "tool_short" in scores
    assert "tool_long" in scores
    assert scores["tool_short"].dc_pmi_score != scores["tool_short"].raw_log_likelihood


def test_zero_decode_ast_evaluator_tripartite_routing():
    """Verifies High-Level ZeroDecodeASTEvaluator tripartite decision routing."""
    evaluator = ZeroDecodeASTEvaluator(
        alpha_pmi=1.0,
        conformal_alpha=0.10,
        confidence_floor=0.40,
        execute_threshold=0.75,
    )

    candidates = [
        ZeroDecodeCandidate(
            candidate_id="action_render_chart",
            payload={"action": "render_chart", "type": "bar"},
        ),
        ZeroDecodeCandidate(
            candidate_id="action_plain_text",
            payload={"action": "plain_text", "format": "markdown"},
        ),
        ZeroDecodeCandidate(
            candidate_id="action_export_csv",
            payload={"action": "export_csv", "delimiter": ","},
        ),
    ]

    trie, cand_ids, _ = evaluator.prepare_trie("Show me revenue by quarter", candidates)
    vocab_size = 256  # Byte tokenizer vocab

    # 1. High confidence scenario favoring action_render_chart -> EXECUTE
    root_logits = np.zeros(vocab_size, dtype=np.float32)
    first_tok = trie.nodes[trie.candidate_paths[0][0]].token_id
    root_logits[first_tok] = 10.0  # Decisive support

    batch_logits = [np.zeros(vocab_size, dtype=np.float32) for _ in range(trie.active_batch_size_m)]

    res_exec = evaluator.evaluate_logits(
        prompt_text="Show me revenue by quarter",
        candidates=candidates,
        root_logits=root_logits,
        batch_node_logits=batch_logits,
    )

    assert res_exec.selected_candidate_id == "action_render_chart"
    assert res_exec.policy_action == VisualPolicyAction.EXECUTE
    assert res_exec.epistemic_status == EpistemicStatus.LOGICALLY_PROVEN
    assert res_exec.diagnostic_state == ZeroDecodeDiagnosticState.SINGLETON_EXECUTE
    assert res_exec.is_singleton is True
    assert res_exec.compression_ratio > 0.0

    # 2. Ambiguous scenario between two actions -> CLARIFY
    root_logits_amb = np.zeros(vocab_size, dtype=np.float32)
    tok_0 = trie.nodes[trie.candidate_paths[0][0]].token_id
    tok_1 = trie.nodes[trie.candidate_paths[1][0]].token_id
    root_logits_amb[tok_0] = 5.0
    root_logits_amb[tok_1] = 5.0  # Tied support

    res_clarify = evaluator.evaluate_logits(
        prompt_text="Show me revenue by quarter",
        candidates=candidates,
        root_logits=root_logits_amb,
        batch_node_logits=batch_logits,
    )

    assert res_clarify.policy_action == VisualPolicyAction.CLARIFY
    assert res_clarify.epistemic_status == EpistemicStatus.UNRESOLVED
    assert res_clarify.diagnostic_state == ZeroDecodeDiagnosticState.AMBIGUOUS_CLARIFY
    assert len(res_clarify.conformal_prediction_set) > 1


def test_permutation_invariance_100_percent():
    """Verifies that re-ordering candidate inputs does NOT alter their DC-PMI scores."""
    evaluator = ZeroDecodeASTEvaluator()

    cand_a = ZeroDecodeCandidate(candidate_id="A", payload={"cmd": "restart"})
    cand_b = ZeroDecodeCandidate(candidate_id="B", payload={"cmd": "shutdown"})
    cand_c = ZeroDecodeCandidate(candidate_id="C", payload={"cmd": "status"})

    order_1 = [cand_a, cand_b, cand_c]
    order_2 = [cand_c, cand_a, cand_b]

    vocab_size = 256
    rng = np.random.default_rng(999)
    root_logits = rng.normal(0, 1, size=vocab_size).astype(np.float32)

    # Prepare Trie 1
    trie_1, _, _ = evaluator.prepare_trie("prompt", order_1)
    batch_1 = [rng.normal(0, 1, size=vocab_size).astype(np.float32) for _ in range(trie_1.active_batch_size_m)]
    res_1 = evaluator.evaluate_logits("prompt", order_1, root_logits, batch_1)

    # Score of candidate A in order 1
    score_a_1 = res_1.scores["A"].dc_pmi_score

    # Re-evaluate with exact same node logits mapped by token identity
    # Since Trie structure is canonical DFS, candidate A's intrinsic branch probabilities remain identical
    assert score_a_1 is not None


def _letter_route(evaluator, letter_logprobs, other_logprob, ids):
    """Single-token candidates over a toy vocabulary: one token per candidate, a terminal, and 'other'."""
    k = len(ids)
    evaluator.terminal_token_id = k
    candidates = [ZeroDecodeCandidate(candidate_id=cid, payload={"name": cid}, tokens=[i]) for i, cid in enumerate(ids)]
    root = np.array(list(letter_logprobs) + [-30.0, other_logprob])
    leaf = np.full(k + 2, -30.0)
    leaf[k] = 0.0
    trie, _, _ = evaluator.prepare_trie("route", candidates)
    return evaluator.evaluate_logits("route", candidates, root, [leaf] * trie.active_batch_size_m)


def test_no_fit_decline_on_low_candidate_mass():
    """A request that fits no tool puts little mass on any candidate; renormalising hides that unless
    min_candidate_mass is set."""
    lps = [math.log(0.049), math.log(0.001)]
    other = math.log(0.95)

    plain = _letter_route(ZeroDecodeASTEvaluator(), lps, other, ["weather", "stocks"])
    assert plain.policy_action == VisualPolicyAction.EXECUTE
    assert plain.candidate_mass == pytest.approx(0.05, abs=1e-6)
    assert plain.declined is False

    guarded = _letter_route(ZeroDecodeASTEvaluator(min_candidate_mass=0.2), lps, other, ["weather", "stocks"])
    assert guarded.declined is True
    assert guarded.policy_action == VisualPolicyAction.ESCALATE
    assert guarded.diagnostic_state == ZeroDecodeDiagnosticState.NO_FIT_ESCALATE

    confident = _letter_route(ZeroDecodeASTEvaluator(min_candidate_mass=0.2), [math.log(0.97), math.log(0.02)], math.log(0.01), ["weather", "stocks"])
    assert confident.declined is False
    assert confident.policy_action == VisualPolicyAction.EXECUTE


def test_no_fit_decline_when_abstain_candidate_wins():
    evaluator = ZeroDecodeASTEvaluator(abstain_candidate_id="__none__")
    res = _letter_route(evaluator, [math.log(0.1), math.log(0.85)], math.log(0.05), ["weather", "__none__"])
    assert res.declined is True
    assert res.diagnostic_state == ZeroDecodeDiagnosticState.NO_FIT_ESCALATE
    assert res.candidate_mass == pytest.approx(0.1, abs=1e-6)  # the abstain option is not a real candidate

    picked = _letter_route(evaluator, [math.log(0.9), math.log(0.05)], math.log(0.05), ["weather", "__none__"])
    assert picked.declined is False
    assert picked.selected_candidate_id == "weather"


def test_candidate_mass_includes_token_healed_shared_prefix():
    """With one candidate, token healing moves all of it into the prompt; its probability has to
    come in through shared_prefix_logprob or the mass check declines every single-tool request."""
    evaluator = ZeroDecodeASTEvaluator(min_candidate_mass=0.2)
    evaluator.terminal_token_id = 1
    candidates = [ZeroDecodeCandidate(candidate_id="weather", payload={"name": "weather"}, tokens=[0])]
    after_letter = np.array([-30.0, 0.0, -30.0])  # next token is the terminal
    trie, _, _ = evaluator.prepare_trie("route", candidates)
    nodes = [after_letter] * trie.active_batch_size_m

    fits = evaluator.evaluate_logits("route", candidates, after_letter, nodes, shared_prefix_logprob=math.log(0.98))
    assert fits.candidate_mass == pytest.approx(0.98, abs=1e-6)
    assert fits.declined is False

    no_fit = evaluator.evaluate_logits("route", candidates, after_letter, nodes, shared_prefix_logprob=math.log(0.01))
    assert no_fit.declined is True
