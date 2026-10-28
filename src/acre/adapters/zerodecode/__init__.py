"""ACRE Adapters: Zero-Decode Package.

Tree-Masked Zero-Decode AST Evaluation on Gemma 4 PLE / llama.cpp:
- Prefix-Trie compilation with DFS topological ordering and terminal leaf elision.
- 2D Tree-Attention Mask builder with sliding window RoPE.
- Domain-Conditional PMI (DC-PMI) calibration to eliminate boilerplate dilution and BPE split bias.
- 100% permutation-invariant tool-dispatch and structured decision routing.
"""

from src.acre.adapters.zerodecode.contracts import (
    ZeroDecodeCandidate,
    ZeroDecodeDiagnosticState,
    ZeroDecodeInferenceResult,
    ZeroDecodeScoreDetail,
)
from src.acre.adapters.zerodecode.trie import (
    ASTTrieNode,
    CompiledASTTrie,
    build_2d_tree_attention_mask,
    build_compressed_trie,
    canonicalize_json_ast,
    compile_candidates_with_token_healing,
    longest_common_token_prefix,
)
from src.acre.adapters.zerodecode.calibrator import (
    compute_log_partition,
    extract_trie_branch_logprobs,
    score_and_calibrate_candidates,
    softmax_from_scores,
)
from src.acre.adapters.zerodecode.evaluator import ZeroDecodeASTEvaluator

__all__ = [
    "ASTTrieNode",
    "CompiledASTTrie",
    "ZeroDecodeASTEvaluator",
    "ZeroDecodeCandidate",
    "ZeroDecodeDiagnosticState",
    "ZeroDecodeInferenceResult",
    "ZeroDecodeScoreDetail",
    "build_2d_tree_attention_mask",
    "build_compressed_trie",
    "canonicalize_json_ast",
    "compile_candidates_with_token_healing",
    "compute_log_partition",
    "extract_trie_branch_logprobs",
    "longest_common_token_prefix",
    "score_and_calibrate_candidates",
    "softmax_from_scores",
]
