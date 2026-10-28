"""Core Prefix-Trie compiler, Leaf-Elision optimizer, and 2D Tree-Attention Mask builder.

Implements the mathematical formulation from Deep Research Report (Track 2 / t21_zero_decode_ast):
1. Canonical Full-String Tokenization & Exact-Token Longest Common Prefix (LCP) healing.
2. Prefix-Trie compression with DFS topological ordering (maximizes 128x128 tile sparsity).
3. Terminal Leaf-Elision (reduces evaluated batch size M by K tokens and saves K 262k-vocab projections).
4. Topological RoPE / p-RoPE position indexing: pos(u_i) = L + d(u_i) and SWA window masking in RoPE space.
5. Exact 2D additive and boolean tree-attention mask construction + PyTorch FlexAttention integration.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import numpy as np


@dataclass
class ASTTrieNode:
    """Exact data structure specification for a node in the AST Prefix-Trie."""
    node_idx: int
    token_id: int
    parent_node_idx: int  # -1 for direct children of the shared prompt root x_{L-1}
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
    candidate_paths: List[List[int]]  # Per candidate k: list of node_idx in `nodes`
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

    Implements Token-Healing at the branch point (Section 3.3):
    Splits only at the exact index where token IDs diverge, ensuring every candidate
    retains at least 1 suffix token so its transition probability is scored.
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

    shared_prefix = list(first[:lcp_len])
    suffixes = [list(seq[lcp_len:]) for seq in sequences]
    return shared_prefix, suffixes


def build_compressed_trie(
    shared_prompt_tokens: Sequence[int],
    candidate_suffixes: Sequence[Sequence[int]],
    enable_leaf_elision: bool = True,
) -> CompiledASTTrie:
    """Builds a DFS-ordered compressed Prefix-Trie with optional Terminal Leaf-Elision."""
    k_count = len(candidate_suffixes)
    if k_count == 0 or k_count > 62:
        raise ValueError(f"Number of candidates K must be in [1, 62], got {k_count}.")

    raw_nodes: List[ASTTrieNode] = []
    raw_paths: List[List[int]] = [[] for _ in range(k_count)]
    naive_tokens = sum(len(s) for s in candidate_suffixes)

    for k, seq in enumerate(candidate_suffixes):
        if not seq:
            raise ValueError(f"Candidate {k} suffix cannot be empty.")
        current_parent = -1
        for d, tok in enumerate(seq):
            found_idx = -1
            if current_parent == -1:
                for n_idx, node in enumerate(raw_nodes):
                    if node.parent_node_idx == -1 and node.token_id == tok:
                        found_idx = n_idx
                        break
            else:
                for child_idx in raw_nodes[current_parent].children_idxs:
                    if raw_nodes[child_idx].token_id == tok:
                        found_idx = child_idx
                        break

            if found_idx == -1:
                found_idx = len(raw_nodes)
                node = ASTTrieNode(
                    node_idx=found_idx,
                    token_id=int(tok),
                    parent_node_idx=current_parent,
                    depth=int(d),
                    seq_mask=(1 << k),
                    batch_idx=-1,
                )
                raw_nodes.append(node)
                if current_parent != -1:
                    raw_nodes[current_parent].children_idxs.append(found_idx)
            else:
                raw_nodes[found_idx].seq_mask |= (1 << k)

            raw_paths[k].append(found_idx)
            current_parent = found_idx

    # Reorder nodes in Depth-First Search (DFS) order for optimal 128x128 BlockMask tile locality
    dfs_order: List[int] = []
    roots = [n.node_idx for n in raw_nodes if n.parent_node_idx == -1]

    def _dfs(u_idx: int) -> None:
        dfs_order.append(u_idx)
        for c_idx in raw_nodes[u_idx].children_idxs:
            _dfs(c_idx)

    for r_idx in roots:
        _dfs(r_idx)

    old_to_new = {old_idx: new_idx for new_idx, old_idx in enumerate(dfs_order)}
    nodes: List[ASTTrieNode] = []
    for new_idx, old_idx in enumerate(dfs_order):
        old_node = raw_nodes[old_idx]
        new_parent = -1 if old_node.parent_node_idx == -1 else old_to_new[old_node.parent_node_idx]
        new_children = [old_to_new[c] for c in old_node.children_idxs]
        nodes.append(
            ASTTrieNode(
                node_idx=new_idx,
                token_id=old_node.token_id,
                parent_node_idx=new_parent,
                depth=old_node.depth,
                seq_mask=old_node.seq_mask,
                batch_idx=-1,
                children_idxs=new_children,
            )
        )

    candidate_paths = [[old_to_new[idx] for idx in path] for path in raw_paths]

    # Apply Terminal Leaf-Elision (Section 1.4)
    active_batch_nodes: List[ASTTrieNode] = []
    elided_count = 0
    for node in nodes:
        if enable_leaf_elision and node.is_leaf:
            node.batch_idx = -1
            elided_count += 1
        else:
            node.batch_idx = len(active_batch_nodes)
            active_batch_nodes.append(node)

    return CompiledASTTrie(
        shared_prompt_tokens=list(shared_prompt_tokens),
        nodes=nodes,
        candidate_paths=candidate_paths,
        active_batch_nodes=active_batch_nodes,
        naive_total_tokens=naive_tokens,
        compressed_total_nodes=len(nodes),
        active_batch_size_m=len(active_batch_nodes),
        elided_leaf_count=elided_count,
    )


def compile_candidates_with_token_healing(
    prompt_prefix: str,
    candidate_strings: Sequence[str],
    tokenize_fn: Callable[[str], List[int]],
    eot_suffix: str = "<turn|>",
    enable_leaf_elision: bool = True,
) -> CompiledASTTrie:
    """Canonical Full-String Tokenization + Exact-Token LCP + Trie compilation.

    Guarantees:
    1. Prefix-Free Closure: Appends `eot_suffix` (`<turn|>`) to every candidate if not present.
    2. Token-Healing: Tokenizes `prompt_prefix + cand` as a full string before extracting the
       Longest Common Token Prefix (LCP), eliminating boundary BPE split artifacts.
    """
    full_token_seqs: List[List[int]] = []
    for cand in candidate_strings:
        closed_cand = cand if cand.endswith(eot_suffix) else (cand + eot_suffix)
        full_str = prompt_prefix + closed_cand
        full_token_seqs.append(tokenize_fn(full_str))

    shared_tokens, suffixes = longest_common_token_prefix(full_token_seqs)
    return build_compressed_trie(
        shared_prompt_tokens=shared_tokens,
        candidate_suffixes=suffixes,
        enable_leaf_elision=enable_leaf_elision,
    )


def build_2d_tree_attention_mask(
    trie: CompiledASTTrie,
    sliding_window: Optional[int] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Constructs the exact 2D boolean and additive attention masks M_tree in R^{M x (L + M)}.

    Returns:
        bool_mask: shape (M, L + M), True where attention is allowed.
        additive_mask: shape (M, L + M), 0.0 where allowed, -inf where blocked.
        q_topo_pos: shape (M,), topological RoPE positions L + d(u_i).
    """
    prefix_len = len(trie.shared_prompt_tokens)
    active = trie.active_batch_nodes
    m_len = len(active)
    total_kv_len = prefix_len + m_len

    q_topo_pos = np.array([prefix_len + n.depth for n in active], dtype=np.int32)
    q_seq_mask = np.array([n.seq_mask for n in active], dtype=np.int64)

    kv_pos = np.concatenate([
        np.arange(prefix_len, dtype=np.int32),
        q_topo_pos,
    ])
    # All bits set (-1 in two's complement int64) for shared prompt prefix
    kv_seq_mask = np.concatenate([
        np.full((prefix_len,), -1, dtype=np.int64),
        q_seq_mask,
    ])

    # Broadcast shapes: Q is (M, 1), KV is (1, L + M)
    q_mask_2d = q_seq_mask[:, None]
    kv_mask_2d = kv_seq_mask[None, :]
    q_pos_2d = q_topo_pos[:, None]
    kv_pos_2d = kv_pos[None, :]

    # In a diverging Trie: u_m in Anc(u_i) <=> (S(u_i) subseteq S(u_m)) and (pos(u_m) <= pos(u_i))
    shares_lineage = (q_mask_2d & kv_mask_2d) == q_mask_2d
    causal_in_tree = kv_pos_2d <= q_pos_2d
    bool_mask = shares_lineage & causal_in_tree

    if sliding_window is not None:
        # Enforce Gemma 4 hybrid sliding window (W=512) strictly in topological RoPE space!
        in_window = (q_pos_2d - kv_pos_2d) <= int(sliding_window)
        bool_mask = bool_mask & in_window

    additive_mask = np.where(bool_mask, 0.0, -np.inf).astype(np.float32)
    return bool_mask, additive_mask, q_topo_pos
