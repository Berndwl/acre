"""Schema matching implementations and global alignment solvers.

Implements all 5 comparison variants with uniform candidate formation,
Hungarian alignment, unmatched/null support, and ambiguity margin tracking.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment

from research.track1.h04_dbsa.contracts import (
    ColumnProfile,
    MatchPrediction,
    SchemaMatchingProblem,
    TableSchema,
)
from research.track1.h04_dbsa.embeddings import (
    FrozenEmbeddingModel,
    cosine_similarity,
    get_embedding_provider,
)
from research.track1.h04_dbsa.features import (
    compute_distribution_similarity,
    compute_lexical_similarity,
    compute_relational_context_similarity,
)


class BaseSchemaMatcher(ABC):
    """Abstract base schema matcher guaranteeing uniform candidate formation and alignment."""

    def __init__(self, name: str, unmatched_threshold: float = 0.40) -> None:
        self.name = name
        self.unmatched_threshold = unmatched_threshold

    @abstractmethod
    def compute_similarity_matrix(
        self,
        source_table: TableSchema,
        target_table: TableSchema,
    ) -> np.ndarray:
        """Compute pairwise similarity matrix S in [0, 1]^(M x N)."""
        pass

    def match(
        self,
        problem: SchemaMatchingProblem,
        mode: str = "one-to-one",  # "one-to-one" (Hungarian) or "many-to-one" (Greedy top-1)
    ) -> Tuple[List[MatchPrediction], float]:
        """Execute matching and return predictions with latency in milliseconds."""
        t0 = time.perf_counter()
        sim_matrix = self.compute_similarity_matrix(problem.source_table, problem.target_table)
        source_cols = problem.source_table.column_names
        target_cols = problem.target_table.column_names
        m = len(source_cols)
        n = len(target_cols)

        predictions: List[MatchPrediction] = []

        if m == 0 or n == 0:
            for sc in source_cols:
                predictions.append(
                    MatchPrediction(
                        source_column=sc,
                        target_column=None,
                        score=0.0,
                        top2_margin=0.0,
                    )
                )
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return predictions, latency_ms

        if mode == "one-to-one":
            # Hungarian algorithm for 1-to-1 matching
            # Cost matrix C = 1.0 - S
            cost_matrix = 1.0 - sim_matrix
            row_ind, col_ind = linear_sum_assignment(cost_matrix)
            assigned_targets: Dict[int, int] = {r: c for r, c in zip(row_ind, col_ind)}

            for r, src_col in enumerate(source_cols):
                row_scores = sim_matrix[r]
                sorted_indices = np.argsort(row_scores)[::-1]
                top1_val = float(row_scores[sorted_indices[0]])
                top2_val = float(row_scores[sorted_indices[1]]) if len(sorted_indices) > 1 else 0.0
                margin = float(top1_val - top2_val)

                candidate_dict = {target_cols[c]: float(row_scores[c]) for c in range(n)}

                assigned_col_idx = assigned_targets.get(r)
                if assigned_col_idx is not None:
                    assigned_score = float(row_scores[assigned_col_idx])
                    if assigned_score >= self.unmatched_threshold:
                        pred_target = target_cols[assigned_col_idx]
                        pred_score = assigned_score
                    else:
                        pred_target = None
                        pred_score = assigned_score
                else:
                    pred_target = None
                    pred_score = 0.0

                predictions.append(
                    MatchPrediction(
                        source_column=src_col,
                        target_column=pred_target,
                        score=pred_score,
                        top2_margin=margin,
                        candidate_scores=candidate_dict,
                    )
                )
        else:
            # Many-to-one mode: each source column independently picks best target column
            for r, src_col in enumerate(source_cols):
                row_scores = sim_matrix[r]
                sorted_indices = np.argsort(row_scores)[::-1]
                best_idx = sorted_indices[0]
                top1_val = float(row_scores[best_idx])
                top2_val = float(row_scores[sorted_indices[1]]) if len(sorted_indices) > 1 else 0.0
                margin = float(top1_val - top2_val)

                candidate_dict = {target_cols[c]: float(row_scores[c]) for c in range(n)}
                pred_target = target_cols[best_idx] if top1_val >= self.unmatched_threshold else None

                predictions.append(
                    MatchPrediction(
                        source_column=src_col,
                        target_column=pred_target,
                        score=top1_val,
                        top2_margin=margin,
                        candidate_scores=candidate_dict,
                    )
                )

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return predictions, latency_ms


class NamesOnlyMatcher(BaseSchemaMatcher):
    """Baseline 1: Lexical matching using only column names."""

    def __init__(self, unmatched_threshold: float = 0.45) -> None:
        super().__init__("NamesOnly", unmatched_threshold)

    def compute_similarity_matrix(
        self,
        source_table: TableSchema,
        target_table: TableSchema,
    ) -> np.ndarray:
        source_cols = source_table.column_names
        target_cols = target_table.column_names
        matrix = np.zeros((len(source_cols), len(target_cols)), dtype=np.float32)

        for i, sc in enumerate(source_cols):
            for j, tc in enumerate(target_cols):
                matrix[i, j] = compute_lexical_similarity(sc, tc)

        return matrix


class StatsOnlyMatcher(BaseSchemaMatcher):
    """Baseline 2: Instance-based matching using only column distribution statistics."""

    def __init__(self, unmatched_threshold: float = 0.50) -> None:
        super().__init__("StatsOnly", unmatched_threshold)

    def compute_similarity_matrix(
        self,
        source_table: TableSchema,
        target_table: TableSchema,
    ) -> np.ndarray:
        source_cols = source_table.column_names
        target_cols = target_table.column_names
        matrix = np.zeros((len(source_cols), len(target_cols)), dtype=np.float32)

        for i, sc in enumerate(source_cols):
            sp = source_table.columns[sc]
            for j, tc in enumerate(target_cols):
                tp = target_table.columns[tc]
                matrix[i, j] = compute_distribution_similarity(sp, tp)

        return matrix


class FrozenEmbeddingsMatcher(BaseSchemaMatcher):
    """Baseline 3: Semantic matching using frozen embeddings."""

    def __init__(
        self,
        embedding_model: Optional[FrozenEmbeddingModel] = None,
        unmatched_threshold: float = 0.55,
    ) -> None:
        super().__init__("FrozenEmbeddings", unmatched_threshold)
        self.embedding_model = embedding_model or get_embedding_provider()

    def compute_similarity_matrix(
        self,
        source_table: TableSchema,
        target_table: TableSchema,
    ) -> np.ndarray:
        source_cols = source_table.column_names
        target_cols = target_table.column_names
        matrix = np.zeros((len(source_cols), len(target_cols)), dtype=np.float32)

        # Build column text descriptors
        src_texts = [source_table.columns[sc].to_serialized_descriptor() for sc in source_cols]
        tgt_texts = [target_table.columns[tc].to_serialized_descriptor() for tc in target_cols]

        src_embs = self.embedding_model.embed(src_texts)
        tgt_embs = self.embedding_model.embed(tgt_texts)

        for i in range(len(source_cols)):
            for j in range(len(target_cols)):
                matrix[i, j] = cosine_similarity(src_embs[i], tgt_embs[j])

        return matrix


class DBSA_HybridMatcher(BaseSchemaMatcher):
    """Method 4: Embeddings + Distribution Statistics (DBSA-Hybrid)."""

    def __init__(
        self,
        embedding_model: Optional[FrozenEmbeddingModel] = None,
        unmatched_threshold: float = 0.48,
        w_emb: float = 0.50,
        w_stats: float = 0.35,
        w_lex: float = 0.15,
    ) -> None:
        super().__init__("EmbeddingsPlusStats", unmatched_threshold)
        self.embedding_model = embedding_model or get_embedding_provider()
        self.w_emb = w_emb
        self.w_stats = w_stats
        self.w_lex = w_lex

    def compute_similarity_matrix(
        self,
        source_table: TableSchema,
        target_table: TableSchema,
    ) -> np.ndarray:
        source_cols = source_table.column_names
        target_cols = target_table.column_names
        matrix = np.zeros((len(source_cols), len(target_cols)), dtype=np.float32)

        src_texts = [source_table.columns[sc].to_serialized_descriptor() for sc in source_cols]
        tgt_texts = [target_table.columns[tc].to_serialized_descriptor() for tc in target_cols]
        src_embs = self.embedding_model.embed(src_texts)
        tgt_embs = self.embedding_model.embed(tgt_texts)

        for i, sc in enumerate(source_cols):
            sp = source_table.columns[sc]
            for j, tc in enumerate(target_cols):
                tp = target_table.columns[tc]

                s_lex = compute_lexical_similarity(sc, tc)
                s_stat = compute_distribution_similarity(sp, tp)
                s_emb = cosine_similarity(src_embs[i], tgt_embs[j])

                score = self.w_emb * s_emb + self.w_stats * s_stat + self.w_lex * s_lex
                matrix[i, j] = max(0.0, min(1.0, score))

        return matrix


class DBSA_StructMatcher(BaseSchemaMatcher):
    """Method 5: Embeddings + Distribution Statistics + Relational Structure (DBSA-Struct)."""

    def __init__(
        self,
        embedding_model: Optional[FrozenEmbeddingModel] = None,
        unmatched_threshold: float = 0.46,
        w_emb: float = 0.40,
        w_stats: float = 0.30,
        w_struct: float = 0.20,
        w_lex: float = 0.10,
    ) -> None:
        super().__init__("EmbeddingsPlusStatsPlusStructure", unmatched_threshold)
        self.embedding_model = embedding_model or get_embedding_provider()
        self.w_emb = w_emb
        self.w_stats = w_stats
        self.w_struct = w_struct
        self.w_lex = w_lex

    def compute_similarity_matrix(
        self,
        source_table: TableSchema,
        target_table: TableSchema,
    ) -> np.ndarray:
        source_cols = source_table.column_names
        target_cols = target_table.column_names
        matrix = np.zeros((len(source_cols), len(target_cols)), dtype=np.float32)

        src_texts = [source_table.columns[sc].to_serialized_descriptor() for sc in source_cols]
        tgt_texts = [target_table.columns[tc].to_serialized_descriptor() for tc in target_cols]
        src_embs = self.embedding_model.embed(src_texts)
        tgt_embs = self.embedding_model.embed(tgt_texts)

        # Store column embeddings map for relational neighborhood extraction
        col_embs: Dict[Tuple[str, str], List[float]] = {}
        for sc, emb in zip(source_cols, src_embs):
            col_embs[(source_table.name, sc)] = emb
        for tc, emb in zip(target_cols, tgt_embs):
            col_embs[(target_table.name, tc)] = emb

        for i, sc in enumerate(source_cols):
            sp = source_table.columns[sc]
            for j, tc in enumerate(target_cols):
                tp = target_table.columns[tc]

                s_lex = compute_lexical_similarity(sc, tc)
                s_stat = compute_distribution_similarity(sp, tp)
                s_emb = cosine_similarity(src_embs[i], tgt_embs[j])
                s_struct = compute_relational_context_similarity(
                    sp, source_table, tp, target_table, col_embs
                )

                score = (
                    self.w_emb * s_emb
                    + self.w_stats * s_stat
                    + self.w_struct * s_struct
                    + self.w_lex * s_lex
                )
                matrix[i, j] = max(0.0, min(1.0, score))

        return matrix
