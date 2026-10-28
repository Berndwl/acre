"""Schema matcher implementations and global bipartite alignment solvers.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment
import torch

from research.track1_v2.h04_dbsa_v2.contracts import (
    ColumnProfile,
    MatchPrediction,
    SchemaMatchingProblem,
    TableSchema,
)
from research.track1_v2.h04_dbsa_v2.embeddings import (
    FrozenEmbeddingModel,
    cosine_similarity,
    get_embedding_provider,
)
from research.track1_v2.h04_dbsa_v2.features import (
    compute_distribution_similarity,
    compute_lexical_similarity,
    compute_relational_context_similarity,
    compute_type_compatibility,
    extract_pair_features,
)
from research.track1_v2.h04_dbsa_v2.models import GatedMLP


def sinkhorn_assignment(matrix: np.ndarray, temp: float = 0.1, n_iters: int = 20) -> np.ndarray:
    """Sinkhorn soft assignment operator."""
    m, n = matrix.shape
    if m == 0 or n == 0:
        return matrix
    K = np.exp((matrix - np.max(matrix)) / max(temp, 1e-4))
    u = np.ones(m)
    v = np.ones(n)
    for _ in range(n_iters):
        u = 1.0 / np.maximum(K @ v, 1e-8)
        v = 1.0 / np.maximum(K.T @ u, 1e-8)
    P = np.diag(u) @ K @ np.diag(v)
    return P


class BaseSchemaMatcher(ABC):
    """Abstract base schema matcher guaranteeing uniform candidate formation and alignment."""

    def __init__(self, name: str, unmatched_threshold: float = 0.45) -> None:
        self.name = name
        self.unmatched_threshold = unmatched_threshold

    @abstractmethod
    def compute_similarity_matrix(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
    ) -> Tuple[np.ndarray, float, float]:
        """Returns (sim_matrix, scoring_latency_ms, struct_latency_ms)."""
        pass

    def match(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
        solver: str = "hungarian",  # "hungarian" or "sinkhorn"
    ) -> Tuple[List[MatchPrediction], Dict[str, float]]:
        """Execute matching and return predictions with phase latencies."""
        source_cols = problem.source_table.column_names
        target_cols = problem.target_table.column_names
        m = len(source_cols)
        n = len(target_cols)

        # 1. Scoring phase
        t_score_0 = time.perf_counter()
        sim_matrix, score_ms, struct_ms = self.compute_similarity_matrix(problem, col_embeddings)

        # 2. Assignment phase
        t_assign_0 = time.perf_counter()
        predictions: List[MatchPrediction] = []

        if m == 0 or n == 0:
            for sc in source_cols:
                predictions.append(MatchPrediction(source_column=sc, target_column=None, score=0.0, top2_margin=0.0))
            assign_ms = (time.perf_counter() - t_assign_0) * 1000.0
            latencies = {
                "feature_ms": struct_ms,
                "scoring_ms": score_ms,
                "assignment_ms": assign_ms,
                "total_ms": score_ms + assign_ms,
            }
            return predictions, latencies

        if solver == "hungarian":
            cost_matrix = 1.0 - sim_matrix
            row_ind, col_ind = linear_sum_assignment(cost_matrix)
            assigned_targets = {r: c for r, c in zip(row_ind, col_ind)}

            for r, src_col in enumerate(source_cols):
                row_scores = sim_matrix[r]
                sorted_idx = np.argsort(row_scores)[::-1]
                top1_val = float(row_scores[sorted_idx[0]])
                top2_val = float(row_scores[sorted_idx[1]]) if len(sorted_idx) > 1 else 0.0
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
            # Sinkhorn soft assignment
            P = sinkhorn_assignment(sim_matrix, temp=0.1)
            row_ind = np.arange(m)
            col_ind = np.argmax(P, axis=1)
            for r, src_col in enumerate(source_cols):
                best_c = col_ind[r]
                best_score = float(sim_matrix[r, best_c])
                row_scores = sim_matrix[r]
                sorted_idx = np.argsort(row_scores)[::-1]
                top1_val = float(row_scores[sorted_idx[0]])
                top2_val = float(row_scores[sorted_idx[1]]) if len(sorted_idx) > 1 else 0.0
                margin = float(top1_val - top2_val)

                candidate_dict = {target_cols[c]: float(row_scores[c]) for c in range(n)}
                pred_target = target_cols[best_c] if best_score >= self.unmatched_threshold else None
                predictions.append(
                    MatchPrediction(
                        source_column=src_col,
                        target_column=pred_target,
                        score=best_score,
                        top2_margin=margin,
                        candidate_scores=candidate_dict,
                    )
                )

        assign_ms = (time.perf_counter() - t_assign_0) * 1000.0
        latencies = {
            "feature_ms": struct_ms,
            "scoring_ms": score_ms,
            "assignment_ms": assign_ms,
            "total_ms": score_ms + assign_ms,
        }
        return predictions, latencies


class LexicalTypeBaseline(BaseSchemaMatcher):
    """Baseline 1: Strong lexical similarity guarded by type compatibility."""

    def __init__(self, unmatched_threshold: float = 0.40) -> None:
        super().__init__("LexicalTypeBaseline", unmatched_threshold)

    def compute_similarity_matrix(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
    ) -> Tuple[np.ndarray, float, float]:
        t0 = time.perf_counter()
        src_table = problem.source_table
        tgt_table = problem.target_table
        m, n = len(src_table.columns), len(tgt_table.columns)
        matrix = np.zeros((m, n), dtype=np.float32)

        for i, sc in enumerate(src_table.column_names):
            sp = src_table.columns[sc]
            for j, tc in enumerate(tgt_table.column_names):
                tp = tgt_table.columns[tc]
                s_lex = compute_lexical_similarity(sc, tc)
                s_type = compute_type_compatibility(sp.data_type, tp.data_type)
                # Hard type guard
                matrix[i, j] = s_lex * (1.0 if s_type >= 0.5 else 0.1)

        elapsed = (time.perf_counter() - t0) * 1000.0
        return matrix, elapsed, 0.0


class StatsOnlyMatcher(BaseSchemaMatcher):
    """Baseline 2: Pure instance-based statistics on independent samples."""

    def __init__(self, unmatched_threshold: float = 0.48) -> None:
        super().__init__("StatsOnly", unmatched_threshold)

    def compute_similarity_matrix(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
    ) -> Tuple[np.ndarray, float, float]:
        t0 = time.perf_counter()
        src_table = problem.source_table
        tgt_table = problem.target_table
        m, n = len(src_table.columns), len(tgt_table.columns)
        matrix = np.zeros((m, n), dtype=np.float32)

        for i, sc in enumerate(src_table.column_names):
            sp = src_table.columns[sc]
            for j, tc in enumerate(tgt_table.column_names):
                tp = tgt_table.columns[tc]
                matrix[i, j] = compute_distribution_similarity(sp, tp)

        elapsed = (time.perf_counter() - t0) * 1000.0
        return matrix, elapsed, 0.0


class EmbeddingOnlyMatcher(BaseSchemaMatcher):
    """Baseline 3: Frozen embedding cosine similarity over column descriptors."""

    def __init__(self, unmatched_threshold: float = 0.52) -> None:
        super().__init__("EmbeddingOnly", unmatched_threshold)

    def compute_similarity_matrix(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
    ) -> Tuple[np.ndarray, float, float]:
        t0 = time.perf_counter()
        src_table = problem.source_table
        tgt_table = problem.target_table
        m, n = len(src_table.columns), len(tgt_table.columns)
        matrix = np.zeros((m, n), dtype=np.float32)

        for i, sc in enumerate(src_table.column_names):
            v1 = col_embeddings.get((src_table.name, sc))
            for j, tc in enumerate(tgt_table.column_names):
                v2 = col_embeddings.get((tgt_table.name, tc))
                if v1 is not None and v2 is not None:
                    matrix[i, j] = cosine_similarity(v1, v2)
                else:
                    matrix[i, j] = 0.0

        elapsed = (time.perf_counter() - t0) * 1000.0
        return matrix, elapsed, 0.0


class StatsPlusEmbedding_Fixed(BaseSchemaMatcher):
    """Method 4: Fixed-weight hybrid of stats + embeddings + lexical."""

    def __init__(
        self,
        unmatched_threshold: float = 0.46,
        w_stat: float = 0.50,
        w_emb: float = 0.35,
        w_lex: float = 0.15,
    ) -> None:
        super().__init__("StatsPlusEmbedding_Fixed", unmatched_threshold)
        self.w_stat = w_stat
        self.w_emb = w_emb
        self.w_lex = w_lex

    def compute_similarity_matrix(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
    ) -> Tuple[np.ndarray, float, float]:
        t0 = time.perf_counter()
        src_table = problem.source_table
        tgt_table = problem.target_table
        m, n = len(src_table.columns), len(tgt_table.columns)
        matrix = np.zeros((m, n), dtype=np.float32)

        for i, sc in enumerate(src_table.column_names):
            sp = src_table.columns[sc]
            v1 = col_embeddings.get((src_table.name, sc))
            for j, tc in enumerate(tgt_table.column_names):
                tp = tgt_table.columns[tc]
                v2 = col_embeddings.get((tgt_table.name, tc))

                s_stat = compute_distribution_similarity(sp, tp)
                s_lex = compute_lexical_similarity(sc, tc)
                s_emb = cosine_similarity(v1, v2) if (v1 is not None and v2 is not None) else 0.5
                matrix[i, j] = max(0.0, min(1.0, self.w_stat * s_stat + self.w_emb * s_emb + self.w_lex * s_lex))

        elapsed = (time.perf_counter() - t0) * 1000.0
        return matrix, elapsed, 0.0


class StatsPlusEmbeddingPlusStruct_Fixed(BaseSchemaMatcher):
    """Method 5: Fixed-weight hybrid enriched with pre-matching relational structure."""

    def __init__(
        self,
        unmatched_threshold: float = 0.45,
        w_stat: float = 0.40,
        w_emb: float = 0.30,
        w_struct: float = 0.20,
        w_lex: float = 0.10,
    ) -> None:
        super().__init__("StatsPlusEmbeddingPlusStruct_Fixed", unmatched_threshold)
        self.w_stat = w_stat
        self.w_emb = w_emb
        self.w_struct = w_struct
        self.w_lex = w_lex

    def compute_similarity_matrix(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
    ) -> Tuple[np.ndarray, float, float]:
        t0 = time.perf_counter()
        src_table = problem.source_table
        tgt_table = problem.target_table
        m, n = len(src_table.columns), len(tgt_table.columns)
        matrix = np.zeros((m, n), dtype=np.float32)

        t_struct_0 = time.perf_counter()
        struct_ms = 0.0

        for i, sc in enumerate(src_table.column_names):
            sp = src_table.columns[sc]
            v1 = col_embeddings.get((src_table.name, sc))
            for j, tc in enumerate(tgt_table.column_names):
                tp = tgt_table.columns[tc]
                v2 = col_embeddings.get((tgt_table.name, tc))

                s_stat = compute_distribution_similarity(sp, tp)
                s_lex = compute_lexical_similarity(sc, tc)
                s_emb = cosine_similarity(v1, v2) if (v1 is not None and v2 is not None) else 0.5
                s_struct = compute_relational_context_similarity(sp, src_table, tp, tgt_table, col_embeddings)

                score = (
                    self.w_stat * s_stat
                    + self.w_emb * s_emb
                    + self.w_struct * s_struct
                    + self.w_lex * s_lex
                )
                matrix[i, j] = max(0.0, min(1.0, score))

        struct_ms = (time.perf_counter() - t_struct_0) * 1000.0
        elapsed = (time.perf_counter() - t0) * 1000.0
        return matrix, elapsed, struct_ms


class GatedMLP_LearnedMatcher(BaseSchemaMatcher):
    """Method 6: Learned Gated MLP projecting feature vectors to affinity scores."""

    def __init__(self, model: GatedMLP, unmatched_threshold: float = 0.44) -> None:
        super().__init__("GatedMLP_Learned", unmatched_threshold)
        self.model = model
        self.model.eval()

    def compute_similarity_matrix(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
    ) -> Tuple[np.ndarray, float, float]:
        t0 = time.perf_counter()
        src_table = problem.source_table
        tgt_table = problem.target_table
        m, n = len(src_table.columns), len(tgt_table.columns)
        matrix = np.zeros((m, n), dtype=np.float32)

        feats = []
        for i, sc in enumerate(src_table.column_names):
            sp = src_table.columns[sc]
            for j, tc in enumerate(tgt_table.column_names):
                tp = tgt_table.columns[tc]
                feat = extract_pair_features(sp, src_table, tp, tgt_table, col_embeddings)
                feats.append(feat)

        if feats:
            with torch.no_grad():
                tensor_x = torch.tensor(np.array(feats), dtype=torch.float32)
                preds = self.model(tensor_x).squeeze(1).numpy()
                matrix = preds.reshape((m, n))

        elapsed = (time.perf_counter() - t0) * 1000.0
        return matrix, elapsed, 0.0


class Struct_Ablated_CorruptedFK(BaseSchemaMatcher):
    """Ablation: Relational structure matcher with intentionally corrupted/swapped foreign keys."""

    def __init__(self, unmatched_threshold: float = 0.45) -> None:
        super().__init__("Struct_Ablated_CorruptedFK", unmatched_threshold)
        self.w_stat = 0.40
        self.w_emb = 0.30
        self.w_struct = 0.20
        self.w_lex = 0.10

    def compute_similarity_matrix(
        self,
        problem: SchemaMatchingProblem,
        col_embeddings: Dict[Tuple[str, str], List[float]],
    ) -> Tuple[np.ndarray, float, float]:
        t0 = time.perf_counter()
        src_table = problem.source_table
        tgt_table = problem.target_table

        # Create corrupted foreign keys for target table
        corrupted_tgt = TableSchema(
            name=tgt_table.name,
            domain=tgt_table.domain,
            columns=tgt_table.columns,
            foreign_keys=[],  # Stripped / corrupted FKs
        )

        m, n = len(src_table.columns), len(tgt_table.columns)
        matrix = np.zeros((m, n), dtype=np.float32)

        for i, sc in enumerate(src_table.column_names):
            sp = src_table.columns[sc]
            v1 = col_embeddings.get((src_table.name, sc))
            for j, tc in enumerate(tgt_table.column_names):
                tp = tgt_table.columns[tc]
                v2 = col_embeddings.get((tgt_table.name, tc))

                s_stat = compute_distribution_similarity(sp, tp)
                s_lex = compute_lexical_similarity(sc, tc)
                s_emb = cosine_similarity(v1, v2) if (v1 is not None and v2 is not None) else 0.5
                s_struct = compute_relational_context_similarity(sp, src_table, tp, corrupted_tgt, col_embeddings)

                score = (
                    self.w_stat * s_stat
                    + self.w_emb * s_emb
                    + self.w_struct * s_struct
                    + self.w_lex * s_lex
                )
                matrix[i, j] = max(0.0, min(1.0, score))

        elapsed = (time.perf_counter() - t0) * 1000.0
        return matrix, elapsed, 0.0
