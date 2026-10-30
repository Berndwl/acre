"""ACRE Adapters: Reconciliation - Polarized Bilinear Belnap-Dunn Projector & Aggregator.

Implements Sections 1, 2, 4, and 5 of the Deep Research report:
- Hybrid Diagonal + Low-Rank Polarized Bilinear Head (Phi: exact 74,247 parameters < 150,000 budget)
- Cartesian Decomposition W^{+-} = S^{+-} (symmetric domain affinity) + A^{+-} (skew-symmetric implication direction)
- O(d * r) pair evaluation coupled with ContrastiveSubspaceDeprojector (Gram-Schmidt & Oblique LEACE)
- Multi-Source Bilattice Aggregation across 5 T-Conorm families & Dempster's Conflict Mass E_glut = K_Dempster
- Relevance-Gated Log-Product Aggregation (immune to the N-source confounder effect)
- 5-Term Composite Loss (Focal BCE + Simplex Escape Margin + Trace-Cyclic Orthogonality + Cross-Distractor + Brier)
- Proper Scoring Rule (4-state Brier) Temperature Calibration & Split Conformal Prediction quantile q_hat
- Operational 4-valued RAG Controller & HallucinationFirewall routing integrated with EpistemicReasoner.
"""

from __future__ import annotations

import math
import time
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence, Tuple
import numpy as np

if TYPE_CHECKING:
    from src.acre.core.reasoner import EpistemicReasoner
    from src.acre.core.types import ProvenanceRecord

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.adapters.reconciliation.contracts import (
    BelnapAtom,
    BelnapCalibrationReport,
    BelnapCoordinate,
    BelnapProbabilityPartition,
    BelnapVerificationResult,
    LossBreakdown,
    RAGControllerAction,
    SourcePassageEvaluation,
    TNormFamily,
)
from src.acre.adapters.reconciliation.deprojection import ContrastiveSubspaceDeprojector


def _sigmoid(x: float | np.ndarray) -> float | np.ndarray:
    x_clip = np.clip(x, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x_clip))


def _softplus(x: float) -> float:
    x_f = float(x)
    if x_f > 20.0:
        return x_f
    if x_f < -20.0:
        return math.exp(x_f)
    return math.log1p(math.exp(x_f))


class PolarizedBelnapProjector:
    """Hybrid Diagonal + Low-Rank Polarized Bilinear Projector (Phi) mapping frozen d=256
    embeddings onto the continuous Belnap-Dunn bilattice B = ([0, 1]^2, <=_t, <=_k).
    """

    def __init__(
        self,
        dimensions: int = 256,
        rank: int = 64,
        relevance_rank: int = 32,
        deprojector: Optional[ContrastiveSubspaceDeprojector] = None,
        w_diag_pos: Optional[float | np.ndarray] = None,
        w_diag_neg: Optional[float | np.ndarray] = None,
        tau_pos_raw: float = -0.90,
        tau_neg_raw: float = -0.90,
        b_pos: float = -1.20,
        b_neg: float = -1.20,
        b_rel: float = 0.50,
        alpha_pol: float = 6.50,
        eta_0: float = 0.06,
        tau_act: float = 0.60,
        tau_low: float = 0.35,
        m_top: float = 0.25,
        m_cons: float = 0.10,
        theta_min: float = 0.60,
        seed: int = 42,
    ):
        self.dimensions = int(dimensions)
        self.rank = int(rank)
        self.relevance_rank = int(relevance_rank)
        self.deprojector = deprojector or ContrastiveSubspaceDeprojector(dimensions=self.dimensions)

        rng = np.random.default_rng(seed)
        scale = 1.0 / math.sqrt(self.dimensions * self.rank)

        # 1. Positive Low-Rank Factors U^+, V^+ in R^{d x r} (2 * 256 * 64 = 32,768 params)
        self.U_pos: np.ndarray = (rng.standard_normal((self.dimensions, self.rank)) * scale).astype(np.float64)
        self.V_pos: np.ndarray = (rng.standard_normal((self.dimensions, self.rank)) * scale).astype(np.float64)

        # 2. Negative Low-Rank Factors U^-, V^- in R^{d x r} (2 * 256 * 64 = 32,768 params)
        # Initialize orthogonal to U_pos, V_pos so positive and negative subspaces are decoupled at init
        u_neg_raw = (rng.standard_normal((self.dimensions, self.rank)) * scale).astype(np.float64)
        v_neg_raw = (rng.standard_normal((self.dimensions, self.rank)) * scale).astype(np.float64)
        q_u_pos, _ = np.linalg.qr(self.U_pos)
        q_v_pos, _ = np.linalg.qr(self.V_pos)
        self.U_neg: np.ndarray = u_neg_raw - q_u_pos @ (q_u_pos.T @ u_neg_raw)
        self.V_neg: np.ndarray = v_neg_raw - q_v_pos @ (q_v_pos.T @ v_neg_raw)

        # 3. Diagonal Scale Vectors w_diag^+, w_diag^- in R^d (2 * 256 = 512 params)
        if w_diag_pos is None:
            self.w_diag_pos: np.ndarray = np.full(self.dimensions, 2.5, dtype=np.float64)
        elif np.ndim(w_diag_pos) == 0:
            self.w_diag_pos = np.full(self.dimensions, float(w_diag_pos), dtype=np.float64)
        else:
            self.w_diag_pos = np.asarray(w_diag_pos, dtype=np.float64).ravel().copy()

        if w_diag_neg is None:
            self.w_diag_neg: np.ndarray = np.full(self.dimensions, 1.5, dtype=np.float64)
        elif np.ndim(w_diag_neg) == 0:
            self.w_diag_neg = np.full(self.dimensions, float(w_diag_neg), dtype=np.float64)
        else:
            self.w_diag_neg = np.asarray(w_diag_neg, dtype=np.float64).ravel().copy()

        # 4. Topical Relevance Factor U_rel in R^{d x r_rel}, b_rel in R (256 * 32 + 1 = 8,193 params)
        # Construct U_rel with unit-scaled columns so ||U_rel^T u odot U_rel^T v||_1 measures topical overlap
        q_rel, _ = np.linalg.qr(rng.standard_normal((self.dimensions, self.relevance_rank)))
        self.U_rel: np.ndarray = (q_rel * 1.5).astype(np.float64)
        self.b_rel: float = float(b_rel)

        # 5. Six Calibration, Bias & Polarity Scalars (b^+, b^-, tau_tilde^+, tau_tilde^-, alpha_pol, eta_0) in R^6
        self.b_pos: float = float(b_pos)
        self.b_neg: float = float(b_neg)
        self.tau_pos_raw: float = float(tau_pos_raw)
        self.tau_neg_raw: float = float(tau_neg_raw)
        self.alpha_pol: float = float(alpha_pol)
        self.eta_0: float = float(np.clip(eta_0, 1e-4, 0.25))

        # Operational decision thresholds (Section 5 Table)
        self.tau_act: float = float(tau_act)
        self.tau_low: float = float(tau_low)
        self.m_top: float = float(m_top)
        self.m_cons: float = float(m_cons)
        self.theta_min: float = float(theta_min)
        self.q_hat: float = 0.35  # Split Conformal threshold on 1 - p_y

    @property
    def tau_pos(self) -> float:
        """Strictly positive temperature tau^+ = softplus(tau_tilde^+) + 10^-3."""
        return _softplus(self.tau_pos_raw) + 1e-3

    @property
    def tau_neg(self) -> float:
        """Strictly positive temperature tau^- = softplus(tau_tilde^-) + 10^-3."""
        return _softplus(self.tau_neg_raw) + 1e-3

    @property
    def parameter_count(self) -> int:
        """Returns the exact number of trainable parameters in Phi (74,247 for d=256, r=64, r_rel=32)."""
        return (
            int(self.U_pos.size + self.V_pos.size)
            + int(self.U_neg.size + self.V_neg.size)
            + int(self.w_diag_pos.size + self.w_diag_neg.size)
            + int(self.U_rel.size + 1)
            + 6
        )

    def parameter_budget_breakdown(self) -> Dict[str, int]:
        """Returns the exact parameter breakdown matching Section 4.2 Table."""
        pos_lr = int(self.U_pos.size + self.V_pos.size)
        neg_lr = int(self.U_neg.size + self.V_neg.size)
        diag_vecs = int(self.w_diag_pos.size + self.w_diag_neg.size)
        rel_factor = int(self.U_rel.size + 1)
        scalars = 6
        total = pos_lr + neg_lr + diag_vecs + rel_factor + scalars
        return {
            "positive_low_rank_factors": pos_lr,
            "negative_low_rank_factors": neg_lr,
            "diagonal_scale_vectors": diag_vecs,
            "topical_relevance_factor": rel_factor,
            "calibration_bias_polarity_scalars": scalars,
            "total_parameters": total,
            "max_budget": 150000,
        }

    def materialize_operators(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Materializes W^+, W^-, and W_rel in R^{d x d} for algebraic inspection."""
        W_pos = np.diag(self.w_diag_pos) + (self.U_pos @ self.V_pos.T)
        W_neg = np.diag(self.w_diag_neg) + (self.U_neg @ self.V_neg.T)
        W_rel = self.U_rel @ self.U_rel.T
        return W_pos, W_neg, W_rel

    def decompose_cartesian(self) -> Dict[str, np.ndarray]:
        """Decomposes W^+ and W^- into symmetric domain-affinity S^{+-} = 0.5*(W^{+-} + (W^{+-})^T)
        and skew-symmetric implication direction A^{+-} = 0.5*(W^{+-} - (W^{+-})^T) (Section 1.3.4).
        """
        W_pos, W_neg, _ = self.materialize_operators()
        S_pos = 0.5 * (W_pos + W_pos.T)
        A_pos = 0.5 * (W_pos - W_pos.T)
        S_neg = 0.5 * (W_neg + W_neg.T)
        A_neg = 0.5 * (W_neg - W_neg.T)
        return {
            "W_pos": W_pos,
            "S_pos": S_pos,
            "A_pos": A_pos,
            "W_neg": W_neg,
            "S_neg": S_neg,
            "A_neg": A_neg,
        }

    def evaluate_pair(
        self,
        u_claim: np.ndarray,
        v_passage: np.ndarray,
        source_index: int = 0,
        source_id: Optional[str] = None,
    ) -> SourcePassageEvaluation:
        """Evaluates a single (claim u, passage v_i) pair in O(d * r) time without materializing d x d matrices."""
        u = np.asarray(u_claim, dtype=np.float64).ravel()
        v = np.asarray(v_passage, dtype=np.float64).ravel()

        # Step 1: Subspace de-projection u_tilde = P_D^perp u, v_tilde = P_D^perp v
        u_tilde = self.deprojector.deproject(u)
        v_tilde = self.deprojector.deproject(v)

        # Contrastive Type I attribute gate & Type II polarity alignment
        g_attr, rho_attr = self.deprojector.compute_attribute_gate(u, v)
        gamma_pol = self.deprojector.compute_polarity_alignment(u, v)

        # Step 2: O(d * r) Polarized bilinear logits
        diag_pos_term = float(np.sum(u_tilde * self.w_diag_pos * v_tilde))
        lr_pos_term = float(np.dot(self.U_pos.T @ u_tilde, self.V_pos.T @ v_tilde))
        logit_pos = diag_pos_term + lr_pos_term + self.b_pos + (self.alpha_pol * gamma_pol)

        diag_neg_term = float(np.sum(u_tilde * self.w_diag_neg * v_tilde))
        lr_neg_term = float(np.dot(self.U_neg.T @ u_tilde, self.V_neg.T @ v_tilde))
        logit_neg = diag_neg_term + lr_neg_term + self.b_neg - (self.alpha_pol * gamma_pol)

        # Step 3: Local Belnap scores and topical relevance gate
        t_raw = float(_sigmoid(logit_pos / self.tau_pos))
        f_raw = float(_sigmoid(logit_neg / self.tau_neg))

        # Topical relevance: combine L1 low-rank bilinear overlap and skeleton cosine affinity
        u_rel_proj = self.U_rel.T @ u_tilde
        v_rel_proj = self.U_rel.T @ v_tilde
        l1_overlap = float(np.sum(np.abs(u_rel_proj * v_rel_proj)))
        norm_ut = float(np.linalg.norm(u_tilde))
        norm_vt = float(np.linalg.norm(v_tilde))
        cos_skel = abs(float(np.dot(u_tilde, v_tilde)) / (norm_ut * norm_vt + 1e-12))
        rel_logit = l1_overlap + 4.0 * (cos_skel - 0.15) + self.b_rel
        g_rel = float(_sigmoid(rel_logit))

        g_combined = g_attr * g_rel

        # Step 4: Soft noise floor thresholding eta_0
        denom = max(1e-6, 1.0 - self.eta_0)
        t_thresh = max(0.0, (t_raw - self.eta_0) / denom)
        f_thresh = max(0.0, (f_raw - self.eta_0) / denom)

        t_gated = float(np.clip(g_combined * t_thresh, 0.0, 1.0 - 1e-12))
        f_gated = float(np.clip(g_combined * f_thresh, 0.0, 1.0 - 1e-12))

        return SourcePassageEvaluation(
            source_index=source_index,
            source_id=source_id,
            logit_pos=logit_pos,
            logit_neg=logit_neg,
            t_raw=t_raw,
            f_raw=f_raw,
            g_attr=g_attr,
            g_rel=g_rel,
            g_combined=g_combined,
            t_gated=t_gated,
            f_gated=f_gated,
            rho_attr=rho_attr,
            gamma_pol=gamma_pol,
        )

    @staticmethod
    def aggregate_belnap_scores(
        t_scores: Sequence[float],
        f_scores: Sequence[float],
        family: TNormFamily = TNormFamily.GATED_LOG_PRODUCT,
        p: float = 5.0,
    ) -> Tuple[float, float, float, float]:
        """Aggregates N local Belnap evaluations {(t_i, f_i)}_{i=1}^N along the knowledge lattice <=_k.

        Returns:
            (T_agg, F_agg, U_agg, E_glut) where E_glut = K_Dempster is Dempster's conflict mass.
        """
        t_arr = np.clip(np.asarray(t_scores, dtype=np.float64), 0.0, 1.0 - 1e-12)
        f_arr = np.clip(np.asarray(f_scores, dtype=np.float64), 0.0, 1.0 - 1e-12)

        if t_arr.size == 0:
            return 0.0, 0.0, 1.0, 0.0

        if family == TNormFamily.GODEL:
            t_agg = float(np.max(t_arr))
            f_agg = float(np.max(f_arr))
        elif family == TNormFamily.LUKASIEWICZ:
            t_agg = float(min(1.0, np.sum(t_arr)))
            f_agg = float(min(1.0, np.sum(f_arr)))
        elif family == TNormFamily.SCHWEIZER_SKLAR:
            t_agg = float(min(1.0, np.sum(t_arr ** p) ** (1.0 / p)))
            f_agg = float(min(1.0, np.sum(f_arr ** p) ** (1.0 / p)))
        elif family == TNormFamily.LOGSUMEXP:
            beta = max(1e-3, float(p))
            t_agg = float(min(1.0, max(0.0, (1.0 / beta) * np.log(1.0 + np.sum(np.exp(beta * t_arr) - 1.0)))))
            f_agg = float(min(1.0, max(0.0, (1.0 / beta) * np.log(1.0 + np.sum(np.exp(beta * f_arr) - 1.0)))))
        else:
            # PRODUCT and GATED_LOG_PRODUCT: numerically stable log-space product t-conorm
            # T_agg = 1 - exp(sum_i ln(1 - t_i))
            t_agg = float(1.0 - np.exp(np.sum(np.log(1.0 - t_arr))))
            f_agg = float(1.0 - np.exp(np.sum(np.log(1.0 - f_arr))))

        # Compute single-stance ignorance mass u_i = max(0, 1 - t_i - f_i) and Dempster's conflict mass E_glut
        u_arr = np.maximum(0.0, 1.0 - t_arr - f_arr)
        u_agg = float(np.prod(u_arr))

        # Exact algebraic identity (Section 2.2.2):
        # E_glut = T_agg^{(P)} + F_agg^{(P)} + U_agg^{(P)} - 1 = K_Dempster
        t_prod = float(1.0 - np.prod(1.0 - t_arr))
        f_prod = float(1.0 - np.prod(1.0 - f_arr))
        e_glut = max(0.0, t_prod + f_prod + u_agg - 1.0)

        return t_agg, f_agg, u_agg, e_glut

    def verify_claim(
        self,
        u_claim: np.ndarray,
        v_sources: Sequence[np.ndarray] | np.ndarray,
        source_ids: Optional[Sequence[str]] = None,
        family: TNormFamily = TNormFamily.GATED_LOG_PRODUCT,
        p: float = 5.0,
    ) -> BelnapVerificationResult:
        """Executes full multi-source Belnap-Dunn verification and routes to the RAG Controller
        and ACRE governance decision matrix (Section 5 Table).
        """
        t0 = time.perf_counter()

        if isinstance(v_sources, np.ndarray) and v_sources.ndim == 1:
            sources_list = [v_sources]
        else:
            sources_list = [np.asarray(v, dtype=np.float64) for v in v_sources]

        source_evals: List[SourcePassageEvaluation] = []
        for idx, v_vec in enumerate(sources_list):
            sid = source_ids[idx] if source_ids is not None and idx < len(source_ids) else f"src_{idx}"
            ev = self.evaluate_pair(u_claim, v_vec, source_index=idx, source_id=sid)
            source_evals.append(ev)

        return self.route_evaluations(source_evals, family=family, p=p, t0=t0)

    def route_evaluations(
        self,
        source_evals: Sequence[SourcePassageEvaluation],
        family: TNormFamily = TNormFamily.GATED_LOG_PRODUCT,
        p: float = 5.0,
        t0: Optional[float] = None,
    ) -> BelnapVerificationResult:
        """Aggregates per-source evaluations and routes them through the Section 5 decision matrix.

        Shared by the bilinear head (verify_claim) and external per-source judges such as
        CrossEncoderBelnapJudge, which produce SourcePassageEvaluation records from text.
        """
        if t0 is None:
            t0 = time.perf_counter()
        source_evals = list(source_evals)

        if family == TNormFamily.GATED_LOG_PRODUCT:
            t_inputs = [ev.t_gated for ev in source_evals]
            f_inputs = [ev.f_gated for ev in source_evals]
        else:
            # Apply attribute gate g_attr even for non-log-product families so Type I distractors are suppressed
            t_inputs = [ev.g_attr * ev.t_raw for ev in source_evals]
            f_inputs = [ev.g_attr * ev.f_raw for ev in source_evals]

        t_agg, f_agg, u_agg, e_glut = self.aggregate_belnap_scores(
            t_inputs, f_inputs, family=family, p=p
        )

        coord = BelnapCoordinate(t=t_agg, f=f_agg)
        partition = coord.four_probabilities()

        # Route according to Section 5 Operational Decision Matrix
        is_glut_margin = (
            (t_agg + f_agg > 1.0 + self.m_top)
            and (min(t_agg, f_agg) >= self.theta_min)
        )
        is_conformal_glut = bool(e_glut > self.q_hat or partition.p_conflict >= (1.0 - self.q_hat))

        if is_glut_margin or (min(t_agg, f_agg) >= self.theta_min and is_conformal_glut):
            belnap_state = BelnapAtom.CONFLICT
            rag_action = RAGControllerAction.CONFLICT_EXPOSURE
            policy_action = VisualPolicyAction.CLARIFY
            epistemic_status = EpistemicStatus.CONFLICT
            explanation = (
                f"Paraconsistent conflict (⊤): zowel substantiële steun (T_agg={t_agg:.3f}) als "
                f"weerlegging (F_agg={f_agg:.3f}, E_glut={e_glut:.3f}). Rapporteer beide bronposities zonder te hallucineren."
            )
        elif (
            t_agg >= self.tau_act
            and f_agg < self.tau_low
            and (t_agg + f_agg) <= (1.0 - self.m_cons + 0.15)
        ):
            belnap_state = BelnapAtom.TRUE
            rag_action = RAGControllerAction.AFFIRMATIVE_GENERATION
            policy_action = VisualPolicyAction.EXECUTE
            epistemic_status = EpistemicStatus.OBSERVED
            explanation = (
                f"Bevestigde steun (t): T_agg={t_agg:.3f} >= {self.tau_act:.2f} en F_agg={f_agg:.3f} < {self.tau_low:.2f}. "
                f"Veilig voor bevestigende RAG-generatie."
            )
        elif (
            f_agg >= self.tau_act
            and t_agg < self.tau_low
            and (t_agg + f_agg) <= (1.0 - self.m_cons + 0.15)
        ):
            belnap_state = BelnapAtom.FALSE
            rag_action = RAGControllerAction.CORRECTIVE_REFUTATION
            policy_action = VisualPolicyAction.ESCALATE
            epistemic_status = EpistemicStatus.REJECTED
            explanation = (
                f"Directe weerlegging (f): F_agg={f_agg:.3f} >= {self.tau_act:.2f} en T_agg={t_agg:.3f} < {self.tau_low:.2f}. "
                f"Wijs de premisse van de claim af en corrigeer het attribuut."
            )
        elif t_agg < self.tau_low and f_agg < self.tau_low:
            belnap_state = BelnapAtom.UNKNOWN
            rag_action = RAGControllerAction.EPISTEMIC_ABSTENTION
            policy_action = VisualPolicyAction.CLARIFY
            epistemic_status = EpistemicStatus.UNRESOLVED
            explanation = (
                f"Epistemische leemte (⊥): T_agg={t_agg:.3f} < {self.tau_low:.2f} en F_agg={f_agg:.3f} < {self.tau_low:.2f}. "
                f"Weiger te antwoorden en start een gerichte her-opvraging."
            )
        else:
            # Intermediate boundary zone: classify by dominant atom in partition while flagging CLARIFY
            atom_probs = [
                (BelnapAtom.CONFLICT, partition.p_conflict),
                (BelnapAtom.TRUE, partition.p_true),
                (BelnapAtom.FALSE, partition.p_false),
                (BelnapAtom.UNKNOWN, partition.p_unknown),
            ]
            atom_probs.sort(key=lambda item: item[1], reverse=True)
            belnap_state = atom_probs[0][0]
            if belnap_state == BelnapAtom.CONFLICT:
                rag_action = RAGControllerAction.CONFLICT_EXPOSURE
                epistemic_status = EpistemicStatus.CONFLICT
            elif belnap_state == BelnapAtom.FALSE:
                rag_action = RAGControllerAction.CORRECTIVE_REFUTATION
                epistemic_status = EpistemicStatus.REJECTED
            else:
                rag_action = RAGControllerAction.EPISTEMIC_ABSTENTION
                epistemic_status = EpistemicStatus.HYPOTHESIZED
            policy_action = VisualPolicyAction.CLARIFY
            explanation = (
                f"Overgangszone ({belnap_state.value}): T_agg={t_agg:.3f}, F_agg={f_agg:.3f}. "
                f"Vraag aanvullende verificatie vóór executie."
            )

        # Split Conformal Prediction Set over FOUR atoms: s_nc(x, y) = 1 - p_y <= q_hat
        atom_map = [
            (BelnapAtom.TRUE, partition.p_true),
            (BelnapAtom.FALSE, partition.p_false),
            (BelnapAtom.CONFLICT, partition.p_conflict),
            (BelnapAtom.UNKNOWN, partition.p_unknown),
        ]
        prediction_set = [
            atom for atom, prob in atom_map if (1.0 - prob) <= self.q_hat
        ]
        if not prediction_set:
            # Fallback to highest probability atom if q_hat is very tight
            best_atom = max(atom_map, key=lambda item: item[1])[0]
            prediction_set = [best_atom]

        chosen_prob = dict(atom_map)[belnap_state]
        non_conformity_score = 1.0 - chosen_prob
        active_sources = sum(1 for ev in source_evals if (ev.t_gated > 0.0 or ev.f_gated > 0.0))
        latency_ms = (time.perf_counter() - t0) * 1000.0

        return BelnapVerificationResult(
            t_agg=t_agg,
            f_agg=f_agg,
            u_agg=u_agg,
            dempster_conflict_glut=e_glut,
            coordinate=coord,
            partition=partition,
            belnap_state=belnap_state,
            rag_action=rag_action,
            policy_action=policy_action,
            epistemic_status=epistemic_status,
            prediction_set=prediction_set,
            non_conformity_score=non_conformity_score,
            is_conformal_glut=is_conformal_glut,
            num_sources=len(source_evals),
            active_sources=active_sources,
            source_evaluations=source_evals,
            latency_ms=latency_ms,
            explanation=explanation,
        )

    def verify_and_assert(
        self,
        entity: str,
        u_claim: np.ndarray,
        v_sources: Sequence[np.ndarray] | np.ndarray,
        reasoner: "EpistemicReasoner",
        provenance: Optional["ProvenanceRecord"] = None,
        family: TNormFamily = TNormFamily.GATED_LOG_PRODUCT,
    ) -> BelnapVerificationResult:
        """Verifies a claim against N sources and asserts the resulting 4-valued Belnap state
        directly into ACRE's EpistemicReasoner.
        """
        result = self.verify_claim(u_claim, v_sources, family=family)
        reasoner.assert_evidence(
            entity=entity,
            state=result.belnap_state.value,
            provenance=provenance,
        )
        reasoner.forward_chain()
        return result

    def evaluate_loss(
        self,
        samples: Sequence[Tuple[np.ndarray, Sequence[np.ndarray], BelnapAtom]],
        cross_distractors: Optional[Sequence[Tuple[np.ndarray, np.ndarray]]] = None,
        gamma_focal: float = 2.0,
        lambda_margin: float = 1.0,
        lambda_ortho: float = 0.05,
        lambda_cross: float = 1.0,
        lambda_cal: float = 0.5,
        lambda_wd: float = 1e-4,
    ) -> LossBreakdown:
        """Evaluates the 5-term composite training objective L_total(Phi) (Section 4.3):
        1. Bipolar Asymmetric Focal Binary Cross-Entropy (L_focal)
        2. Paraconsistent Simplex Escape & Margin Loss (L_margin)
        3. Polarized Subspace Orthogonality Regularization in O(d * r^2) via trace cyclic property (L_ortho)
        4. Contrastive Hard-Negative De-Projection Loss (L_cross)
        5. 4-State Brier Proper Scoring Rule Calibration Loss (L_cal).
        """
        m_count = max(1, len(samples))
        focal_sum = 0.0
        margin_sum = 0.0
        brier_sum = 0.0
        eps = 1e-7

        target_map = {
            BelnapAtom.TRUE: (1.0, 0.0),
            BelnapAtom.FALSE: (0.0, 1.0),
            BelnapAtom.CONFLICT: (1.0, 1.0),
            BelnapAtom.UNKNOWN: (0.0, 0.0),
        }

        for u_m, v_list, y_atom in samples:
            res = self.verify_claim(u_m, v_list)
            t_m = float(np.clip(res.t_agg, eps, 1.0 - eps))
            f_m = float(np.clip(res.f_agg, eps, 1.0 - eps))
            y_pos, y_neg = target_map[y_atom]

            # 1. Bipolar Asymmetric Focal BCE
            term_pos = (
                y_pos * ((1.0 - t_m) ** gamma_focal) * math.log(t_m)
                + (1.0 - y_pos) * (t_m ** gamma_focal) * math.log(1.0 - t_m)
            )
            term_neg = (
                y_neg * ((1.0 - f_m) ** gamma_focal) * math.log(f_m)
                + (1.0 - y_neg) * (f_m ** gamma_focal) * math.log(1.0 - f_m)
            )
            focal_sum += -(term_pos + term_neg)

            # 2. Paraconsistent Simplex Escape & Margin Loss
            if y_atom == BelnapAtom.CONFLICT:
                escape_err = max(0.0, (1.0 + self.m_top) - (t_m + f_m)) ** 2
                floor_err = max(0.0, self.theta_min - min(t_m, f_m)) ** 2
                margin_sum += escape_err + floor_err
            else:
                cons_err = max(0.0, (t_m + f_m) - (1.0 - self.m_cons)) ** 2
                margin_sum += cons_err

            # 5. 4-State Brier Score
            part = res.partition
            brier_sum += (
                (part.p_true - (1.0 if y_atom == BelnapAtom.TRUE else 0.0)) ** 2
                + (part.p_false - (1.0 if y_atom == BelnapAtom.FALSE else 0.0)) ** 2
                + (part.p_conflict - (1.0 if y_atom == BelnapAtom.CONFLICT else 0.0)) ** 2
                + (part.p_unknown - (1.0 if y_atom == BelnapAtom.UNKNOWN else 0.0)) ** 2
            )

        l_focal = focal_sum / float(m_count)
        l_margin = margin_sum / float(m_count)
        l_cal = brier_sum / float(m_count)

        # 3. Polarized Subspace Orthogonality Regularization in O(d * r^2)
        ut_u = self.U_pos.T @ self.U_neg  # (r, r)
        vt_v = self.V_pos.T @ self.V_neg  # (r, r)
        ortho_u = float(np.sum(ut_u ** 2))
        ortho_v = float(np.sum(vt_v ** 2))
        diag_overlap = float(np.dot(self.w_diag_pos ** 2, self.w_diag_neg ** 2))
        wd_term = float(
            np.sum(self.U_pos ** 2)
            + np.sum(self.V_pos ** 2)
            + np.sum(self.U_neg ** 2)
            + np.sum(self.V_neg ** 2)
            + np.sum(self.w_diag_pos ** 2)
            + np.sum(self.w_diag_neg ** 2)
        )
        l_ortho = ortho_u + ortho_v + 1e-4 * diag_overlap + lambda_wd * wd_term

        # 4. Contrastive Hard-Negative De-Projection Loss
        l_cross = 0.0
        if cross_distractors:
            cross_sum = 0.0
            for u_c, v_cross in cross_distractors:
                ev = self.evaluate_pair(u_c, v_cross)
                cross_sum += (ev.g_combined ** 2) + (ev.t_gated ** 2) + (ev.f_gated ** 2)
            l_cross = cross_sum / float(len(cross_distractors))

        l_total = (
            l_focal
            + lambda_margin * l_margin
            + lambda_ortho * l_ortho
            + lambda_cross * l_cross
            + lambda_cal * l_cal
        )

        return LossBreakdown(
            l_focal=l_focal,
            l_margin=l_margin,
            l_ortho=l_ortho,
            l_cross=l_cross,
            l_cal=l_cal,
            l_total=l_total,
        )

    def calibrate(
        self,
        calibration_samples: Sequence[Tuple[np.ndarray, Sequence[np.ndarray], BelnapAtom]],
        alpha: float = 0.10,
        optimize_temperatures: bool = True,
    ) -> BelnapCalibrationReport:
        """Executes Phase-2 Proper Scoring Rule (4-state Brier) calibration for (tau^+, tau^-, eta_0)
        while keeping U^{+-}, V^{+-}, w_diag^{+-} frozen, followed by Split Conformal quantile q_hat
        calibration for finite-sample coverage P(y_true in C_alpha(u, {v_i})) >= 1 - alpha (Section 4.3.5).
        """
        n_cal = len(calibration_samples)
        if n_cal == 0:
            raise ValueError("calibration_samples cannot be empty")

        tau_pos_before = self.tau_pos
        tau_neg_before = self.tau_neg
        eta_0_before = self.eta_0
        brier_before = self.evaluate_loss(calibration_samples).l_cal

        if optimize_temperatures:
            best_brier = brier_before
            best_params = (self.tau_pos_raw, self.tau_neg_raw, self.eta_0)

            # Coordinate grid search over temperature raw parameters and noise floor eta_0
            for t_raw_cand in (-2.0, -1.5, -1.2, -0.8, -0.4, 0.0):
                for eta_cand in (0.02, 0.05, 0.08):
                    self.tau_pos_raw = t_raw_cand
                    self.tau_neg_raw = t_raw_cand
                    self.eta_0 = eta_cand
                    cand_brier = self.evaluate_loss(calibration_samples).l_cal
                    if cand_brier < best_brier:
                        best_brier = cand_brier
                        best_params = (t_raw_cand, t_raw_cand, eta_cand)

            self.tau_pos_raw, self.tau_neg_raw, self.eta_0 = best_params

        brier_after = self.evaluate_loss(calibration_samples).l_cal

        # Compute Split Conformal non-conformity scores s_nc(x_m, y_m) = 1 - p_{y_m, m}
        nc_scores = np.empty(n_cal, dtype=np.float64)
        for idx, (u_m, v_list, y_atom) in enumerate(calibration_samples):
            res = self.verify_claim(u_m, v_list)
            part = res.partition
            prob_map = {
                BelnapAtom.TRUE: part.p_true,
                BelnapAtom.FALSE: part.p_false,
                BelnapAtom.CONFLICT: part.p_conflict,
                BelnapAtom.UNKNOWN: part.p_unknown,
            }
            nc_scores[idx] = 1.0 - prob_map[y_atom]

        q_level = float(np.clip(math.ceil((n_cal + 1) * (1.0 - alpha)) / float(n_cal), 0.0, 1.0))
        self.q_hat = float(np.quantile(nc_scores, q_level, method="higher"))

        # Verify empirical coverage and average set size at calibrated q_hat
        covered = 0
        set_sizes = []
        for u_m, v_list, y_atom in calibration_samples:
            res = self.verify_claim(u_m, v_list)
            set_sizes.append(len(res.prediction_set))
            if y_atom in res.prediction_set:
                covered += 1

        return BelnapCalibrationReport(
            alpha=alpha,
            q_hat=self.q_hat,
            tau_pos_before=tau_pos_before,
            tau_neg_before=tau_neg_before,
            eta_0_before=eta_0_before,
            tau_pos_after=self.tau_pos,
            tau_neg_after=self.tau_neg,
            eta_0_after=self.eta_0,
            brier_score_before=brier_before,
            brier_score_after=brier_after,
            empirical_coverage=covered / float(n_cal),
            average_set_size=float(np.mean(set_sizes)),
            num_calibration_samples=n_cal,
        )
