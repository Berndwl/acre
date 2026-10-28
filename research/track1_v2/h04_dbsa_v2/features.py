"""Feature extraction, dynamic statistical profiling, and similarity computations for schema matching.
"""

from __future__ import annotations

from collections import Counter
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from research.track1_v2.h04_dbsa_v2.contracts import (
    ColumnDataType,
    ColumnProfile,
    ForeignKeyRelation,
    TableSchema,
)


def tokenize_name(name: str) -> List[str]:
    """Tokenize column or table name by snake_case, camelCase, and punctuation."""
    s1 = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    s2 = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", s1)
    tokens = [t.lower() for t in re.split(r"[_\-\s\.]+", s2) if t]
    return tokens


def levenshtein_distance(s1: str, s2: str) -> int:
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
    if not s1 and not s2:
        return 1.0
    max_len = max(len(s1), len(s2))
    if max_len == 0:
        return 1.0
    dist = levenshtein_distance(s1.lower(), s2.lower())
    return max(0.0, 1.0 - (dist / max_len))


def char_ngram_jaccard(s1: str, s2: str, n: int = 3) -> float:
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
    c1, c2 = col1_name.lower().strip(), col2_name.lower().strip()
    if c1 == c2:
        return 1.0
    lev = normalized_levenshtein_similarity(c1, c2)
    ngram = char_ngram_jaccard(c1, c2, n=3)
    t1 = tokenize_name(c1)
    t2 = tokenize_name(c2)
    tok = token_jaccard_similarity(t1, t2)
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
    (ColumnDataType.DATETIME, ColumnDataType.STRING): 0.35,
    (ColumnDataType.STRING, ColumnDataType.DATETIME): 0.35,
    (ColumnDataType.BOOLEAN, ColumnDataType.BOOLEAN): 1.0,
    (ColumnDataType.BOOLEAN, ColumnDataType.INTEGER): 0.4,
    (ColumnDataType.INTEGER, ColumnDataType.BOOLEAN): 0.4,
}


def compute_type_compatibility(t1: ColumnDataType, t2: ColumnDataType) -> float:
    if t1 == t2:
        return 1.0
    return TYPE_COMPATIBILITY_MATRIX.get((t1, t2), 0.1)


# Regex pattern detectors
REGEX_PATTERNS = {
    "email": re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$"),
    "date_iso": re.compile(r"^\d{4}-\d{2}-\d{2}"),
    "phone": re.compile(r"^\+?[\d\s\-\(\)]{7,15}$"),
    "uuid": re.compile(r"^[0-9a-fA-F\-]{8,36}$"),
    "iban": re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{4,30}$"),
}


def profile_column_from_raw_values(
    name: str,
    table_name: str,
    data_type: ColumnDataType,
    raw_values: Sequence[Any],
) -> ColumnProfile:
    """Dynamically profile a column strictly from a raw sample list."""
    total_count = len(raw_values)
    if total_count == 0:
        return ColumnProfile(
            name=name,
            table_name=table_name,
            data_type=data_type,
            total_count=0,
            null_count=0,
            null_ratio=0.0,
            unique_count=0,
            unique_ratio=0.0,
        )

    null_count = sum(1 for v in raw_values if v is None or str(v).strip() in ("", "NULL", "None", "nan"))
    null_ratio = float(null_count / total_count)
    non_nulls = [v for v in raw_values if v is not None and str(v).strip() not in ("", "NULL", "None", "nan")]
    unique_count = len(set(non_nulls))
    unique_ratio = float(unique_count / max(len(non_nulls), 1))

    # Numeric metrics
    min_val, max_val, mean_val, std_val = None, None, None, None
    quantiles = []
    if data_type in (ColumnDataType.INTEGER, ColumnDataType.FLOAT):
        numeric_vals = []
        for v in non_nulls:
            try:
                numeric_vals.append(float(v))
            except (ValueError, TypeError):
                pass
        if numeric_vals:
            min_val = float(np.min(numeric_vals))
            max_val = float(np.max(numeric_vals))
            mean_val = float(np.mean(numeric_vals))
            std_val = float(np.std(numeric_vals))
            quantiles = [float(q) for q in np.percentile(numeric_vals, [10, 25, 50, 75, 90])]

    # Textual / Character metrics
    str_vals = [str(v) for v in non_nulls]
    avg_str_len = float(np.mean([len(s) for s in str_vals])) if str_vals else 0.0
    max_str_len = int(max((len(s) for s in str_vals), default=0))

    # Shannon Entropy of value distribution
    counts = Counter(str_vals)
    probs = [c / len(str_vals) for c in counts.values()]
    entropy = float(-sum(p * math.log2(p) for p in probs if p > 0)) if probs else 0.0

    # Pattern matches
    pattern_matches = {}
    if str_vals:
        for p_name, regex in REGEX_PATTERNS.items():
            matched = sum(1 for s in str_vals if regex.match(s))
            pattern_matches[p_name] = float(matched / len(str_vals))

    # Frequent tokens
    token_counter: Counter[str] = Counter()
    for s in str_vals:
        for t in tokenize_name(s):
            if len(t) > 2:
                token_counter[t] += 1
    frequent_tokens = [tok for tok, _ in token_counter.most_common(10)]
    sample_values = str_vals[:10]

    return ColumnProfile(
        name=name,
        table_name=table_name,
        data_type=data_type,
        total_count=total_count,
        null_count=null_count,
        null_ratio=null_ratio,
        unique_count=unique_count,
        unique_ratio=unique_ratio,
        min_val=min_val,
        max_val=max_val,
        mean_val=mean_val,
        std_val=std_val,
        quantiles=quantiles,
        avg_str_length=avg_str_len,
        max_str_length=max_str_len,
        entropy=entropy,
        regex_pattern_matches=pattern_matches,
        frequent_tokens=frequent_tokens,
        sample_values=sample_values,
    )


def compute_distribution_similarity(col1: ColumnProfile, col2: ColumnProfile) -> float:
    """Compute purely statistical instance-based similarity between two independently sampled columns."""
    scores: List[float] = []
    weights: List[float] = []

    # 1. Type compatibility
    type_comp = compute_type_compatibility(col1.data_type, col2.data_type)
    scores.append(type_comp)
    weights.append(0.30)

    # 2. Null ratio similarity
    null_diff = abs(col1.null_ratio - col2.null_ratio)
    scores.append(max(0.0, 1.0 - null_diff))
    weights.append(0.10)

    # 3. Unique ratio similarity
    unique_diff = abs(col1.unique_ratio - col2.unique_ratio)
    scores.append(max(0.0, 1.0 - unique_diff))
    weights.append(0.15)

    # 4. Numeric distribution similarity (quantiles)
    if col1.quantiles and col2.quantiles and len(col1.quantiles) == len(col2.quantiles):
        scale1 = max(abs(col1.min_val or 0.0), abs(col1.max_val or 1.0), 1.0)
        scale2 = max(abs(col2.min_val or 0.0), abs(col2.max_val or 1.0), 1.0)
        norm_q1 = [q / scale1 for q in col1.quantiles]
        norm_q2 = [q / scale2 for q in col2.quantiles]
        q_dist = sum(abs(a - b) for a, b in zip(norm_q1, norm_q2)) / len(norm_q1)
        scores.append(max(0.0, 1.0 - min(q_dist, 1.0)))
        weights.append(0.25)
    elif col1.data_type in (ColumnDataType.INTEGER, ColumnDataType.FLOAT) and col2.data_type in (ColumnDataType.INTEGER, ColumnDataType.FLOAT):
        scores.append(0.5)
        weights.append(0.15)

    # 5. String length similarity
    if col1.avg_str_length is not None and col2.avg_str_length is not None:
        max_avg = max(col1.avg_str_length, col2.avg_str_length, 1.0)
        len_diff = abs(col1.avg_str_length - col2.avg_str_length)
        scores.append(max(0.0, 1.0 - (len_diff / max_avg)))
        weights.append(0.10)

    # 6. Regex pattern match overlap
    patterns = set(col1.regex_pattern_matches.keys()) | set(col2.regex_pattern_matches.keys())
    if patterns:
        pat_diffs = [abs(col1.regex_pattern_matches.get(p, 0.0) - col2.regex_pattern_matches.get(p, 0.0)) for p in patterns]
        scores.append(max(0.0, 1.0 - (sum(pat_diffs) / len(patterns))))
        weights.append(0.10)

    # 7. Entropy similarity
    if col1.entropy is not None and col2.entropy is not None:
        max_ent = max(col1.entropy, col2.entropy, 1.0)
        ent_diff = abs(col1.entropy - col2.entropy)
        scores.append(max(0.0, 1.0 - (ent_diff / max_ent)))
        weights.append(0.10)

    # 8. Token overlap Jaccard
    val_sim = token_jaccard_similarity(col1.frequent_tokens, col2.frequent_tokens)
    scores.append(val_sim)
    weights.append(0.10)

    total_weight = sum(weights)
    return float(sum(s * w for s, w in zip(scores, weights)) / total_weight)


def compute_relational_context_similarity(
    col1: ColumnProfile,
    table1: TableSchema,
    col2: ColumnProfile,
    table2: TableSchema,
    col_embeddings: Dict[Tuple[str, str], List[float]],
) -> float:
    """Pre-matching relational context similarity using only available schema relations."""
    scores: List[float] = []
    weights: List[float] = []

    # 1. Foreign key role alignment (outgoing vs incoming vs none)
    fk1_out = any(fk.source_column == col1.name for fk in table1.foreign_keys)
    fk1_in = any(fk.target_column == col1.name for fk in table1.foreign_keys)
    fk2_out = any(fk.source_column == col2.name for fk in table2.foreign_keys)
    fk2_in = any(fk.target_column == col2.name for fk in table2.foreign_keys)

    if fk1_out == fk2_out and fk1_in == fk2_in:
        fk_role_sim = 1.0
    elif fk1_out == fk2_out or fk1_in == fk2_in:
        fk_role_sim = 0.5
    else:
        fk_role_sim = 0.1
    scores.append(fk_role_sim)
    weights.append(0.35)

    # 2. Neighbor column semantic context (pooled representation of other columns in the table)
    neighbors1 = [col_embeddings[(table1.name, c)] for c in table1.column_names if c != col1.name and (table1.name, c) in col_embeddings]
    neighbors2 = [col_embeddings[(table2.name, c)] for c in table2.column_names if c != col2.name and (table2.name, c) in col_embeddings]

    if neighbors1 and neighbors2:
        dim = len(neighbors1[0])
        mean1 = [sum(v[i] for v in neighbors1) / len(neighbors1) for i in range(dim)]
        mean2 = [sum(v[i] for v in neighbors2) / len(neighbors2) for i in range(dim)]
        dot = sum(a * b for a, b in zip(mean1, mean2))
        norm1 = math.sqrt(sum(a * a for a in mean1))
        norm2 = math.sqrt(sum(b * b for b in mean2))
        if norm1 > 1e-9 and norm2 > 1e-9:
            neighbor_sim = max(0.0, min(1.0, (dot / (norm1 * norm2) + 1.0) / 2.0))
            scores.append(neighbor_sim)
            weights.append(0.45)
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
    weights.append(0.20)

    total_weight = sum(weights)
    return float(sum(s * w for s, w in zip(scores, weights)) / total_weight)


def extract_pair_features(
    col1: ColumnProfile,
    table1: TableSchema,
    col2: ColumnProfile,
    table2: TableSchema,
    col_embeddings: Dict[Tuple[str, str], List[float]],
) -> np.ndarray:
    """Extract an 8-dimensional normalized feature vector for Gated MLP ranking."""
    s_lex = compute_lexical_similarity(col1.name, col2.name)
    s_type = compute_type_compatibility(col1.data_type, col2.data_type)
    s_null = max(0.0, 1.0 - abs(col1.null_ratio - col2.null_ratio))
    s_uniq = max(0.0, 1.0 - abs(col1.unique_ratio - col2.unique_ratio))

    # Numeric quantile sim
    if col1.quantiles and col2.quantiles and len(col1.quantiles) == len(col2.quantiles):
        scale1 = max(abs(col1.min_val or 0.0), abs(col1.max_val or 1.0), 1.0)
        scale2 = max(abs(col2.min_val or 0.0), abs(col2.max_val or 1.0), 1.0)
        norm_q1 = [q / scale1 for q in col1.quantiles]
        norm_q2 = [q / scale2 for q in col2.quantiles]
        q_dist = sum(abs(a - b) for a, b in zip(norm_q1, norm_q2)) / len(norm_q1)
        s_quant = max(0.0, 1.0 - min(q_dist, 1.0))
    else:
        s_quant = 0.5 if col1.data_type == col2.data_type else 0.0

    # String length sim
    if col1.avg_str_length is not None and col2.avg_str_length is not None:
        max_avg = max(col1.avg_str_length, col2.avg_str_length, 1.0)
        s_len = max(0.0, 1.0 - (abs(col1.avg_str_length - col2.avg_str_length) / max_avg))
    else:
        s_len = 0.5

    # Embedding sim
    v1 = col_embeddings.get((table1.name, col1.name))
    v2 = col_embeddings.get((table2.name, col2.name))
    if v1 is not None and v2 is not None:
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        s_emb = max(0.0, min(1.0, (dot / (norm1 * norm2) + 1.0) / 2.0)) if norm1 > 1e-9 and norm2 > 1e-9 else 0.5
    else:
        s_emb = 0.5

    # Structural context sim
    s_struct = compute_relational_context_similarity(col1, table1, col2, table2, col_embeddings)

    return np.array([s_lex, s_type, s_null, s_uniq, s_quant, s_len, s_emb, s_struct], dtype=np.float32)
