"""Feature extraction, statistical profiling, and similarity computations for schema matching.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from research.track1.h04_dbsa.contracts import (
    ColumnDataType,
    ColumnProfile,
    ForeignKeyRelation,
    TableSchema,
)


def tokenize_name(name: str) -> List[str]:
    """Tokenize column or table name by snake_case, camelCase, and punctuation."""
    # Split camelCase
    s1 = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    s2 = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", s1)
    tokens = [t.lower() for t in re.split(r"[_\-\s\.]+", s2) if t]
    return tokens


def levenshtein_distance(s1: str, s2: str) -> int:
    """Standard dynamic programming Levenshtein distance."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]


def normalized_levenshtein_similarity(s1: str, s2: str) -> float:
    """Normalized similarity in [0, 1]."""
    if not s1 and not s2:
        return 1.0
    max_len = max(len(s1), len(s2))
    if max_len == 0:
        return 1.0
    dist = levenshtein_distance(s1.lower(), s2.lower())
    return max(0.0, 1.0 - (dist / max_len))


def char_ngram_jaccard(s1: str, s2: str, n: int = 3) -> float:
    """Character n-gram Jaccard similarity."""
    s1_clean = f"^{s1.lower()}$"
    s2_clean = f"^{s2.lower()}$"
    if len(s1_clean) < n or len(s2_clean) < n:
        return 1.0 if s1.lower() == s2.lower() else 0.0
    grams1 = {s1_clean[i:i + n] for i in range(len(s1_clean) - n + 1)}
    grams2 = {s2_clean[i:i + n] for i in range(len(s2_clean) - n + 1)}
    union = grams1 | grams2
    if not union:
        return 0.0
    return len(grams1 & grams2) / len(union)


def token_jaccard_similarity(tokens1: Sequence[str], tokens2: Sequence[str]) -> float:
    """Soft token Jaccard similarity accounting for prefixes and abbreviations."""
    s1, s2 = list(tokens1), list(tokens2)
    if not s1 and not s2:
        return 1.0
    if not s1 or not s2:
        return 0.0
    matches = 0.0
    matched2: Set[int] = set()
    for t1 in s1:
        best_match = 0.0
        best_idx = -1
        for j, t2 in enumerate(s2):
            if j in matched2:
                continue
            if t1 == t2:
                score = 1.0
            elif (len(t1) >= 3 and len(t2) >= 3) and (t1.startswith(t2) or t2.startswith(t1)):
                score = 0.85
            else:
                score = normalized_levenshtein_similarity(t1, t2)
                if score < 0.75:
                    score = 0.0
            if score > best_match:
                best_match = score
                best_idx = j
        if best_idx >= 0 and best_match > 0.0:
            matches += best_match
            matched2.add(best_idx)
    union = len(s1) + len(s2) - matches
    return float(matches / max(union, 1e-6))


def compute_lexical_similarity(col1_name: str, col2_name: str) -> float:
    """Comprehensive lexical similarity combining exact, Levenshtein, n-gram, and token Jaccard."""
    c1, c2 = col1_name.lower().strip(), col2_name.lower().strip()
    if c1 == c2:
        return 1.0
    lev = normalized_levenshtein_similarity(c1, c2)
    ngram = char_ngram_jaccard(c1, c2, n=3)
    t1 = tokenize_name(c1)
    t2 = tokenize_name(c2)
    tok = token_jaccard_similarity(t1, t2)
    # Weighted combination
    return float(0.35 * lev + 0.35 * ngram + 0.30 * tok)


TYPE_COMPATIBILITY_MATRIX = {
    (ColumnDataType.INTEGER, ColumnDataType.INTEGER): 1.0,
    (ColumnDataType.FLOAT, ColumnDataType.FLOAT): 1.0,
    (ColumnDataType.INTEGER, ColumnDataType.FLOAT): 0.8,
    (ColumnDataType.FLOAT, ColumnDataType.INTEGER): 0.8,
    (ColumnDataType.INTEGER, ColumnDataType.IDENTIFIER): 0.85,
    (ColumnDataType.IDENTIFIER, ColumnDataType.INTEGER): 0.85,
    (ColumnDataType.STRING, ColumnDataType.STRING): 1.0,
    (ColumnDataType.STRING, ColumnDataType.CATEGORICAL): 0.85,
    (ColumnDataType.CATEGORICAL, ColumnDataType.STRING): 0.85,
    (ColumnDataType.CATEGORICAL, ColumnDataType.CATEGORICAL): 1.0,
    (ColumnDataType.STRING, ColumnDataType.IDENTIFIER): 0.75,
    (ColumnDataType.IDENTIFIER, ColumnDataType.STRING): 0.75,
    (ColumnDataType.DATETIME, ColumnDataType.DATETIME): 1.0,
    (ColumnDataType.DATETIME, ColumnDataType.STRING): 0.4,
    (ColumnDataType.STRING, ColumnDataType.DATETIME): 0.4,
    (ColumnDataType.BOOLEAN, ColumnDataType.BOOLEAN): 1.0,
    (ColumnDataType.BOOLEAN, ColumnDataType.INTEGER): 0.5,
    (ColumnDataType.INTEGER, ColumnDataType.BOOLEAN): 0.5,
}


def compute_type_compatibility(t1: ColumnDataType, t2: ColumnDataType) -> float:
    if t1 == t2:
        return 1.0
    return TYPE_COMPATIBILITY_MATRIX.get((t1, t2), 0.1)


def compute_distribution_similarity(col1: ColumnProfile, col2: ColumnProfile) -> float:
    """Compute statistical instance-based similarity between two columns."""
    scores: List[float] = []
    weights: List[float] = []

    # 1. Type compatibility
    type_comp = compute_type_compatibility(col1.data_type, col2.data_type)
    scores.append(type_comp)
    weights.append(0.30)

    # 2. Null ratio similarity
    null_diff = abs(col1.null_ratio - col2.null_ratio)
    null_sim = max(0.0, 1.0 - null_diff)
    scores.append(null_sim)
    weights.append(0.10)

    # 3. Unique ratio / cardinality similarity
    unique_diff = abs(col1.unique_ratio - col2.unique_ratio)
    unique_sim = max(0.0, 1.0 - unique_diff)
    scores.append(unique_sim)
    weights.append(0.15)

    # 4. Numeric distribution similarity (if both have quantiles)
    if col1.quantiles and col2.quantiles and len(col1.quantiles) == len(col2.quantiles):
        # Scale-invariant normalized quantile distance
        # Normalize each quantile by max(abs(min), abs(max), 1e-6)
        scale1 = max(abs(col1.min_val or 0.0), abs(col1.max_val or 1.0), 1.0)
        scale2 = max(abs(col2.min_val or 0.0), abs(col2.max_val or 1.0), 1.0)
        norm_q1 = [q / scale1 for q in col1.quantiles]
        norm_q2 = [q / scale2 for q in col2.quantiles]
        q_dist = sum(abs(a - b) for a, b in zip(norm_q1, norm_q2)) / len(norm_q1)
        q_sim = max(0.0, 1.0 - min(q_dist, 1.0))
        scores.append(q_sim)
        weights.append(0.25)
    elif col1.data_type in (ColumnDataType.INTEGER, ColumnDataType.FLOAT) and col2.data_type in (ColumnDataType.INTEGER, ColumnDataType.FLOAT):
        # Fallback numeric
        scores.append(0.5)
        weights.append(0.15)

    # 5. Textual / String length similarity
    if col1.avg_str_length is not None and col2.avg_str_length is not None:
        max_avg = max(col1.avg_str_length, col2.avg_str_length, 1.0)
        len_diff = abs(col1.avg_str_length - col2.avg_str_length)
        len_sim = max(0.0, 1.0 - (len_diff / max_avg))
        scores.append(len_sim)
        weights.append(0.10)

    # 6. Regex pattern match overlap
    patterns = set(col1.regex_pattern_matches.keys()) | set(col2.regex_pattern_matches.keys())
    if patterns:
        pat_diffs = []
        for p in patterns:
            v1 = col1.regex_pattern_matches.get(p, 0.0)
            v2 = col2.regex_pattern_matches.get(p, 0.0)
            pat_diffs.append(abs(v1 - v2))
        pat_sim = max(0.0, 1.0 - (sum(pat_diffs) / len(patterns)))
        scores.append(pat_sim)
        weights.append(0.10)

    # 7. Frequent tokens / Sample values Jaccard
    val_sim = token_jaccard_similarity(col1.frequent_tokens, col2.frequent_tokens)
    scores.append(val_sim)
    weights.append(0.15)

    total_weight = sum(weights)
    return float(sum(s * w for s, w in zip(scores, weights)) / total_weight)


def compute_relational_context_similarity(
    col1: ColumnProfile,
    table1: TableSchema,
    col2: ColumnProfile,
    table2: TableSchema,
    col_embeddings: Dict[Tuple[str, str], List[float]],
) -> float:
    """Compute structural and relational context similarity between two columns.
    
    Contextualizes column alignment using:
    1. Table domain & overall schema size/complexity similarity.
    2. Neighbor column context (average embedding similarity of co-occurring columns).
    3. Foreign key topological alignment (is the column part of an incoming or outgoing foreign key?).
    """
    scores: List[float] = []
    weights: List[float] = []

    # 1. Foreign key role alignment
    # Check if col1 and col2 are FK sources or targets
    fk1_out = any(fk.source_column == col1.name for fk in table1.foreign_keys)
    fk1_in = any(fk.target_column == col1.name for fk in table1.foreign_keys)
    fk2_out = any(fk.source_column == col2.name for fk in table2.foreign_keys)
    fk2_in = any(fk.target_column == col2.name for fk in table2.foreign_keys)

    fk_role_sim = 1.0 if (fk1_out == fk2_out and fk1_in == fk2_in) else (0.5 if (fk1_out == fk2_out or fk1_in == fk2_in) else 0.2)
    scores.append(fk_role_sim)
    weights.append(0.25)

    # 2. Neighbor column semantic context (average pooling of neighbor embeddings)
    key1 = (table1.name, col1.name)
    key2 = (table2.name, col2.name)

    # Collect neighbor embeddings
    neighbors1 = [col_embeddings[(table1.name, c)] for c in table1.column_names if c != col1.name and (table1.name, c) in col_embeddings]
    neighbors2 = [col_embeddings[(table2.name, c)] for c in table2.column_names if c != col2.name and (table2.name, c) in col_embeddings]

    if neighbors1 and neighbors2:
        # Mean pooled neighbor vector
        dim = len(neighbors1[0])
        mean1 = [sum(v[i] for v in neighbors1) / len(neighbors1) for i in range(dim)]
        mean2 = [sum(v[i] for v in neighbors2) / len(neighbors2) for i in range(dim)]
        
        # Cosine similarity between neighbor contexts
        dot = sum(a * b for a, b in zip(mean1, mean2))
        norm1 = math.sqrt(sum(a * a for a in mean1))
        norm2 = math.sqrt(sum(b * b for b in mean2))
        if norm1 > 1e-9 and norm2 > 1e-9:
            neighbor_sim = max(0.0, min(1.0, (dot / (norm1 * norm2) + 1.0) / 2.0))
            scores.append(neighbor_sim)
            weights.append(0.50)
        else:
            scores.append(0.5)
            weights.append(0.20)
    else:
        scores.append(0.5)
        weights.append(0.20)

    # 3. Table structural complexity ratio
    c1_count = len(table1.columns)
    c2_count = len(table2.columns)
    max_c = max(c1_count, c2_count, 1)
    table_size_sim = 1.0 - (abs(c1_count - c2_count) / max_c)
    scores.append(table_size_sim)
    weights.append(0.25)

    total_weight = sum(weights)
    return float(sum(s * w for s, w in zip(scores, weights)) / total_weight)
