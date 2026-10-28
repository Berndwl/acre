"""Prefix-Trie compiler, Leaf-Elision optimizer, and 2D Tree-Attention Mask builder.

Implements the mathematical formulation from Direction #21:
1. Canonical Full-String Tokenization & Exact-Token Longest Common Prefix (LCP) healing.
2. Prefix-Trie compression with DFS topological ordering (maximizes 128x128 tile sparsity).
3. Terminal Leaf-Elision (reduces evaluated batch size M by K tokens and saves K 262k-vocab projections).
4. Topological RoPE position indexing: pos(u_i) = L + d(u_i).
5. Exact 2D additive and boolean tree-attention mask construction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import numpy as np


@dataclass
class ASTTrieNode:
    """A node in the AST Prefix-Trie."""
    node_idx: int
    token_id: int
    parent_node_idx: int  # -1 for direct children of the shared prompt root
    depth: int            # Topological depth d(u) from root (0, 1, ...)
    seq_mask: int         # Bitmask: bit k is 1 <=> candidate T_k passes through this node
    batch_idx: int = -1   # Physical index in flattened batch (-1 if elided terminal leaf!)
    children_idxs: List[int] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return len(self.children_idxs) == 0

    @property
    def seq_ids(self) -> List[int]:
        """Returns sorted list of candidate sequence indices k passing through this node."""
        out: List[int] = []
        mask = self.seq_mask
        k = 0
        while mask > 0:
            if mask & 1:
                out.append(k)
            mask >>= 1
            k += 1
        return out


@dataclass
class CompiledASTTrie:
    """Compiled Prefix-Trie ready for single-pass Zero-Decode evaluation."""
    shared_prompt_tokens: List[int]
    nodes: List[ASTTrieNode]
    candidate_paths: List[List[int]]       # Per candidate k: list of node_idx in `nodes`
    active_batch_nodes: List[ASTTrieNode]  # Only non-elided nodes (len == M)
    naive_total_tokens: int
    compressed_total_nodes: int
    active_batch_size_m: int
    elided_leaf_count: int

    @property
    def compression_ratio(self) -> float:
        """Fraction of tokens saved compared to evaluating K separate sequences."""
        if self.naive_total_tokens == 0:
            return 0.0
        return 1.0 - (self.active_batch_size_m / self.naive_total_tokens)


def canonicalize_json_ast(obj: Any, schema_key_order: Optional[Sequence[str]] = None) -> str:
    """RFC 8785 / JCS inspired deterministic canonical JSON serialization without whitespace."""
    if isinstance(obj, dict):
        if schema_key_order:
            order_map = {k: idx for idx, k in enumerate(schema_key_order)}
            keys = sorted(obj.keys(), key=lambda k: (order_map.get(k, 999999), k))
        else:
            keys = sorted(obj.keys())
        items = [f"{json.dumps(str(k), ensure_ascii=False)}:{canonicalize_json_ast(obj[k], None)}" for k in keys]
        return "{" + ",".join(items) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(canonicalize_json_ast(x, None) for x in obj) + "]"
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def longest_common_token_prefix(sequences: Sequence[Sequence[int]]) -> Tuple[List[int], List[List[int]]]:
    """Computes the Exact-Token Longest Common Prefix (LCP) across K token sequences.

    Token-Healing: Splits only at the exact index where token IDs diverge,
    ensuring every candidate retains at least 1 suffix token so its transition probability is scored.
    """
    if not sequences:
        raise ValueError("Cannot compute LCP on empty sequence list.")
    min_len = min(len(seq) for seq in sequences)
    if min_len == 0:
        raise ValueError("All candidate token sequences must be non-empty.")

    # Keep at least 1 token in each candidate suffix so root transition is always scored
    max_lcp = min_len - 1
    lcp_len = 0
    first = sequences[0]
    while lcp_len < max_lcp:
        tok = first[lcp_len]
        if all(seq[lcp_len] == tok for seq in sequences):
            lcp_len += 1
        else:
            break

    prefix = list(first[:lcp_len])
    suffixes = [list(seq[lcp_len:]) for seq in sequences]
    return prefix, suffixes


def build_compressed_trie(
    prompt_tokens: Sequence[int],
    candidate_suffixes: Sequence[Sequence[int]],
    enable_leaf_elision: bool = True,
) -> CompiledASTTrie:
    """Builds a topologically sorted (DFS) Prefix-Trie with terminal leaf elision."""
    k_candidates = len(candidate_suffixes)
    if k_candidates == 0:
        raise ValueError("Must provide at least one candidate sequence.")

    naive_total = sum(len(s) for s in candidate_suffixes)

    # Hierarchical tree representation: (token_id, parent_id) -> node
    class _RawNode:
        def __init__(self, raw_id: int, token_id: int, parent_raw_id: int, depth: int):
            self.raw_id = raw_id
            self.token_id = token_id
            self.parent_raw_id = parent_raw_id
            self.depth = depth
            self.seq_mask = 0
            self.children: Dict[int, _RawNode] = {}

    root = _RawNode(raw_id=-1, token_id=-1, parent_raw_id=-2, depth=-1)
    raw_nodes_counter = 0

    candidate_raw_paths: List[List[_RawNode]] = []
    for k_idx, suffix in enumerate(candidate_suffixes):
        curr = root
        path: List[_RawNode] = []
        for depth_step, tok in enumerate(suffix):
            if tok not in curr.children:
                new_node = _RawNode(
                    raw_id=raw_nodes_counter,
                    token_id=tok,
                    parent_raw_id=curr.raw_id,
                    depth=depth_step,
                )
                raw_nodes_counter += 1
                curr.children[tok] = new_node
            child = curr.children[tok]
            child.seq_mask |= (1 << k_idx)
            path.append(child)
            curr = child
        candidate_raw_paths.append(path)

    # DFS traversal to establish canonical topological order
    dfs_nodes: List[_RawNode] = []

    def _dfs(node: _RawNode):
        for child_tok in sorted(node.children.keys()):
            child = node.children[child_tok]
            dfs_nodes.append(child)
            _dfs(child)

    _dfs(root)

    raw_to_dfs_idx: Dict[int, int] = {rn.raw_id: idx for idx, rn in enumerate(dfs_nodes)}

    # Map raw nodes to ASTTrieNode
    trie_nodes: List[ASTTrieNode] = []
    for idx, rn in enumerate(dfs_nodes):
        parent_idx = raw_to_dfs_idx[rn.parent_raw_id] if rn.parent_raw_id != -1 else -1
        t_node = ASTTrieNode(
            node_idx=idx,
            token_id=rn.token_id,
            parent_node_idx=parent_idx,
            depth=rn.depth,
            seq_mask=rn.seq_mask,
        )
        trie_nodes.append(t_node)

    # Link children
    for t_node in trie_nodes:
        if t_node.parent_node_idx >= 0:
            trie_nodes[t_node.parent_node_idx].children_idxs.append(t_node.node_idx)

    # Candidate paths as indices in trie_nodes
    candidate_paths: List[List[int]] = []
    for rpath in candidate_raw_paths:
        candidate_paths.append([raw_to_dfs_idx[rn.raw_id] for rn in rpath])

    # Terminal Leaf Elision
    active_batch_nodes: List[ASTTrieNode] = []
    elided_count = 0
    batch_idx_counter = 0

    for t_node in trie_nodes:
        if enable_leaf_elision and t_node.is_leaf:
            t_node.batch_idx = -1
            elided_count += 1
        else:
            t_node.batch_idx = batch_idx_counter
            batch_idx_counter += 1
            active_batch_nodes.append(t_node)

    return CompiledASTTrie(
        shared_prompt_tokens=list(prompt_tokens),
        nodes=trie_nodes,
        candidate_paths=candidate_paths,
        active_batch_nodes=active_batch_nodes,
        naive_total_tokens=naive_total,
        compressed_total_nodes=len(trie_nodes),
        active_batch_size_m=len(active_batch_nodes),
        elided_leaf_count=elided_count,
    )


def build_2d_tree_attention_mask(
    trie: CompiledASTTrie,
    sliding_window: Optional[int] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Constructs the non-causal 2D Tree Attention Mask and topological RoPE position IDs."""
    m_len = trie.active_batch_size_m
    prompt_len = len(trie.shared_prompt_tokens)
    total_kv_len = prompt_len + m_len

    bool_mask = np.zeros((m_len, total_kv_len), dtype=bool)
    # 1. Every active batch node can attend to all shared prompt tokens
    bool_mask[:, :prompt_len] = True

    # 2. Build ancestor lookup for each active node
    ancestor_batch_indices: Dict[int, List[int]] = {}
    q_pos = np.zeros(m_len, dtype=np.int64)

    for b_idx, node in enumerate(trie.active_batch_nodes):
        q_pos[b_idx] = prompt_len + node.depth
        ancestors = [b_idx]
        curr = node.parent_node_idx
        while curr >= 0:
            parent = trie.nodes[curr]
            if parent.batch_idx >= 0:
                ancestors.append(parent.batch_idx)
            curr = parent.parent_node_idx
        ancestor_batch_indices[b_idx] = ancestors
        for anc_b_idx in ancestors:
            bool_mask[b_idx, prompt_len + anc_b_idx] = True

    # 3. Apply Sliding Window Attention (SWA)
    if sliding_window is not None and sliding_window > 0:
        kv_pos = np.zeros(total_kv_len, dtype=np.int64)
        kv_pos[:prompt_len] = np.arange(prompt_len, dtype=np.int64)
        for b_idx, node in enumerate(trie.active_batch_nodes):
            kv_pos[prompt_len + b_idx] = prompt_len + node.depth

        q_pos_2d = q_pos[:, None]
        kv_pos_2d = kv_pos[None, :]
        dist = q_pos_2d - kv_pos_2d
        swa_allow = (dist >= 0) & (dist < sliding_window)
        bool_mask = bool_mask & swa_allow

    add_mask = np.where(bool_mask, 0.0, -1e4).astype(np.float32)
    return bool_mask, add_mask, q_pos


def compile_candidates_with_token_healing(
    prompt_tokens: Sequence[int],
    candidate_tokens_list: Sequence[Sequence[int]],
    enable_leaf_elision: bool = True,
) -> Tuple[CompiledASTTrie, List[int]]:
    """Merges exact token prefixes into the prompt (Token Healing) and builds the Prefix-Trie."""
    prefix, suffixes = longest_common_token_prefix(candidate_tokens_list)
    effective_prompt = list(prompt_tokens) + prefix
    trie = build_compressed_trie(
        effective_prompt, suffixes, enable_leaf_elision=enable_leaf_elision
    )
    return trie, effective_prompt
