"""Tests for ACRE Adapters: Reconciliation (Paraconsistent Belnap-Dunn Bilattice & Polarized Bilinear Verification)."""

import time
import numpy as np
import pytest

from src.acre.adapters.reconciliation import (
    BelnapAtom,
    BelnapCalibrationReport,
    BelnapCoordinate,
    BelnapProbabilityPartition,
    BelnapVerificationResult,
    ContrastiveSubspaceDeprojector,
    DeprojectionMode,
    LossBreakdown,
    PolarizedBelnapProjector,
    RAGControllerAction,
    SourcePassageEvaluation,
    TNormFamily,
    apply_tconorm_pair,
    apply_tnorm_pair,
)
from src.acre.adapters.visual import (
    VisualPolicyAction,
    VisualSchemaExtractor,
)
from src.acre.core.reasoner import EpistemicReasoner
from src.acre.core.statuses import EpistemicStatus


def test_section1_fibre_collision_resolution_and_cartesian_decomposition():
    """Verifies Section 1: Standard inner product collapses v^+ + v^- to 0, whereas PolarizedBelnapProjector
    maps v_irr -> (0,0) (bot) and v_conflict = v^+ + v^- -> (1,1) (top) with T + F > 1.
    """
    rng = np.random.default_rng(42)
    d = 256

    # Orthonormal basis vectors u_pos (support channel), u_neg (refutation channel), u_irr (orthogonal)
    q_mat, _ = np.linalg.qr(rng.standard_normal((d, 4)))
    e_pos = q_mat[:, 0]
    e_neg = q_mat[:, 1]
    e_irr = q_mat[:, 2]

    # Claim vector u = (e_pos + e_neg) / sqrt(2)
    u_claim = (e_pos + e_neg) / np.sqrt(2.0)
    # Supporting source v^+ = +gamma * e_pos, Refuting source v^- = -gamma * e_neg (in standard inner product)
    v_plus = 2.5 * e_pos
    v_minus_std = -2.5 * e_neg
    v_conflict_std = v_plus + v_minus_std

    # 1. Verify standard inner product fibre collision: <u, v_irr> == 0 AND <u, v_plus + v_minus_std> == 0
    assert abs(float(np.dot(u_claim, e_irr))) < 1e-12
    assert abs(float(np.dot(u_claim, v_conflict_std))) < 1e-12

    # 2. Construct PolarizedBelnapProjector where W^+ projects onto e_pos and W^- projects onto e_neg
    proj = PolarizedBelnapProjector(dimensions=d, rank=64, relevance_rank=32, b_pos=-2.0, b_neg=-2.0)
    proj.w_diag_pos = np.zeros(d, dtype=np.float64)
    proj.w_diag_neg = np.zeros(d, dtype=np.float64)
    proj.U_pos = np.zeros((d, 64), dtype=np.float64)
    proj.V_pos = np.zeros((d, 64), dtype=np.float64)
    proj.U_neg = np.zeros((d, 64), dtype=np.float64)
    proj.V_neg = np.zeros((d, 64), dtype=np.float64)

    # Set rank-1 active subspace for W^+ along e_pos and W^- along e_neg
    proj.U_pos[:, 0] = 4.0 * e_pos
    proj.V_pos[:, 0] = 4.0 * e_pos
    proj.U_neg[:, 0] = 4.0 * e_neg
    proj.V_neg[:, 0] = 4.0 * e_neg

    v_pos_source = e_pos
    v_neg_source = e_neg
    v_superposition = v_pos_source + v_neg_source

    ev_irr = proj.evaluate_pair(u_claim, e_irr)
    ev_conflict = proj.evaluate_pair(u_claim, v_superposition)

    # Irrelevant fragment maps near bot = (0, 0)
    assert ev_irr.t_raw < 0.10 and ev_irr.f_raw < 0.10
    # Superposition maps near top = (1, 1) escaping the simplex T + F <= 1!
    assert ev_conflict.t_raw > 0.90 and ev_conflict.f_raw > 0.90
    assert (ev_conflict.t_raw + ev_conflict.f_raw) > 1.80

    # 3. Verify Cartesian decomposition W^{+-} = S^{+-} + A^{+-}
    cart = proj.decompose_cartesian()
    u_rand = rng.standard_normal(d)
    v_rand = rng.standard_normal(d)
    # Symmetric part: u^T S^+ v == v^T S^+ u
    assert float(u_rand.T @ cart["S_pos"] @ v_rand) == pytest.approx(float(v_rand.T @ cart["S_pos"] @ u_rand))
    # Skew-symmetric part: u^T A^+ v == -v^T A^+ u and u^T A^+ u == 0
    assert float(u_rand.T @ cart["A_pos"] @ v_rand) == pytest.approx(-float(v_rand.T @ cart["A_pos"] @ u_rand))
    assert abs(float(u_rand.T @ cart["A_pos"] @ u_rand)) < 1e-12


def test_section2_bilattice_algebra_dempster_identity_and_n_confounder_immunity():
    """Verifies Section 2:
    - Interlaced bilattice orders (<=_t, <=_k), De Morgan involutions (~, -), and Gödel 12 distributive laws
    - Exact algebraic identity between Product knowledge-join excess E_glut and Dempster's conflict K_Dempster
    - Immunity of GATED_LOG_PRODUCT against the N=20 noisy irrelevant sources confounder effect.
    """
    bot = BelnapCoordinate(0.0, 0.0)
    top = BelnapCoordinate(1.0, 1.0)
    true_atom = BelnapCoordinate(1.0, 0.0)
    false_atom = BelnapCoordinate(0.0, 1.0)

    # 1. Partial orders <=_t and <=_k
    assert false_atom.truth_le(bot) and bot.truth_le(true_atom)
    assert false_atom.truth_le(top) and top.truth_le(true_atom)
    assert bot.knowledge_le(true_atom) and true_atom.knowledge_le(top)
    assert bot.knowledge_le(false_atom) and false_atom.knowledge_le(top)

    # 2. Epistemic negation ~ and conflation - involutions
    x = BelnapCoordinate(0.72, 0.35)
    y = BelnapCoordinate(0.40, 0.80)
    z = BelnapCoordinate(0.55, 0.25)

    assert x.epistemic_negation().epistemic_negation() == x
    assert x.conflation().conflation().t == pytest.approx(x.t)
    assert bot.epistemic_negation() == bot and top.epistemic_negation() == top
    assert bot.conflation() == top and top.conflation() == bot

    # Fixed point under conflation: -(t, f) == (t, f) <=> t + f == 1
    consistent_pt = BelnapCoordinate(0.65, 0.35)
    assert consistent_pt.is_classical_consistent() is True
    assert x.is_classical_consistent() is False

    # De Morgan laws across truth and knowledge lattices
    lhs_dm = x.truth_meet(y, family=TNormFamily.PRODUCT).epistemic_negation()
    rhs_dm = x.epistemic_negation().truth_join(y.epistemic_negation(), family=TNormFamily.PRODUCT)
    assert lhs_dm.t == pytest.approx(rhs_dm.t) and lhs_dm.f == pytest.approx(rhs_dm.f)

    # Gödel 12-law distributivity: x ^ (y (+) z) == (x ^ y) (+) (x ^ z)
    lhs_dist = x.truth_meet(y.knowledge_join(z, family=TNormFamily.GODEL), family=TNormFamily.GODEL)
    rhs_dist = x.truth_meet(y, family=TNormFamily.GODEL).knowledge_join(
        x.truth_meet(z, family=TNormFamily.GODEL), family=TNormFamily.GODEL
    )
    assert lhs_dist.t == pytest.approx(rhs_dist.t) and lhs_dist.f == pytest.approx(rhs_dist.f)

    # 3. Algebraic identity with Dempster's conflict mass K_Dempster (Section 2.2.2)
    # Single consistent source (N=1, t_1 + f_1 <= 1) MUST have E_glut == 0
    _, _, _, e_glut_single = PolarizedBelnapProjector.aggregate_belnap_scores(
        [0.75], [0.15], family=TNormFamily.PRODUCT
    )
    assert e_glut_single == pytest.approx(0.0, abs=1e-12)

    # Two independent single-stance sources: Source 1 supports (t1=0.8, f1=0), Source 2 refutes (t2=0, f2=0.7)
    # In Dempster-Shafer / TBM: K_Dempster = t1 * f2 = 0.8 * 0.7 = 0.56
    t_agg_p, f_agg_p, u_agg_p, e_glut_pair = PolarizedBelnapProjector.aggregate_belnap_scores(
        [0.80, 0.0], [0.0, 0.70], family=TNormFamily.PRODUCT
    )
    assert e_glut_pair == pytest.approx(0.80 * 0.70, abs=1e-9)
    assert (t_agg_p + f_agg_p + u_agg_p - 1.0) == pytest.approx(e_glut_pair, abs=1e-9)

    # 4. N-Sources Confounder Effect vs. Relevance-Gated Log-Product Aggregation (Section 2.2.3)
    # 20 irrelevant sources each emitting baseline noise epsilon = 0.05:
    noisy_t = [0.05] * 20
    noisy_f = [0.05] * 20
    t_unthresholded, f_unthresholded, _, _ = PolarizedBelnapProjector.aggregate_belnap_scores(
        noisy_t, noisy_f, family=TNormFamily.PRODUCT
    )
    # Unthresholded product inflates 0.05 noise to 1 - 0.95^20 ~ 0.6415!
    assert t_unthresholded == pytest.approx(1.0 - (0.95 ** 20), abs=1e-4)
    assert t_unthresholded > 0.64

    # With soft noise threshold eta_0 = 0.06, gated scores are exact 0.0 -> T_agg = 0.0, F_agg = 0.0
    proj = PolarizedBelnapProjector(dimensions=256, eta_0=0.06)
    rng = np.random.default_rng(10)
    q_orth, _ = np.linalg.qr(rng.standard_normal((256, 21)))
    u_claim = q_orth[:, 0]
    irrelevant_sources = [q_orth[:, i] for i in range(1, 21)]
    res_noisy = proj.verify_claim(u_claim, irrelevant_sources, family=TNormFamily.GATED_LOG_PRODUCT)
    assert res_noisy.t_agg == pytest.approx(0.0, abs=1e-6)
    assert res_noisy.f_agg == pytest.approx(0.0, abs=1e-6)
    assert res_noisy.belnap_state == BelnapAtom.UNKNOWN


def test_section3_contrastive_deprojection_type1_and_type2_distractors():
    """Verifies Section 3:
    - Type I Attribute Distractors ('huurprijs' vs 'waarborgsom') -> suppressed to bot = (0,0) (UNKNOWN)
    - Type II Modifier Distractors ('inclusief BTW' vs 'exclusief BTW') -> flipped from t=(1,0) to f=(0,1) (FALSE)
    - Closed-Form Oblique LEACE idempotency (P_LEACE^perp)^2 == P_LEACE^perp and concept erasure.
    """
    rng = np.random.default_rng(2026)
    d = 256
    q_basis, _ = np.linalg.qr(rng.standard_normal((d, 6)))

    x_domain = q_basis[:, 0]      # Shared financial/contract skeleton ("Het bedrag bedraagt € 500")
    delta_attr = q_basis[:, 1]    # Type I contrast axis: +delta_attr = "huurprijs", -delta_attr = "waarborgsom"
    delta_pol = q_basis[:, 2]     # Type II contrast axis: +delta_pol = "inclusief BTW", -delta_pol = "exclusief BTW"

    deproj = ContrastiveSubspaceDeprojector(dimensions=d, kappa_gate=12.0, theta_act=0.05)
    # Register Type I anchor pair ("huurprijs", "waarborgsom")
    deproj.register_attribute_anchors(pos_anchors=delta_attr, neg_anchors=-delta_attr)
    # Register Type II anchor pair ("inclusief BTW", "exclusief BTW")
    deproj.register_polarity_anchors(pos_anchors=delta_pol, neg_anchors=-delta_pol)

    assert deproj.attr_rank == 1
    assert deproj.pol_rank == 1
    assert deproj.joint_rank == 2

    proj = PolarizedBelnapProjector(
        dimensions=d,
        deprojector=deproj,
        alpha_pol=6.5,
    )

    # Case A: Type I Attribute Distractor ("De huurprijs is € 1.200" vs "De waarborgsom is € 1.500")
    u_rent = (0.85 * x_domain + 0.52 * delta_attr)
    v_deposit = (0.85 * x_domain - 0.52 * delta_attr)

    res_type1 = proj.verify_claim(u_rent, [v_deposit])
    assert res_type1.source_evaluations[0].rho_attr < -0.95
    assert res_type1.source_evaluations[0].g_attr < 0.001
    assert res_type1.t_agg < 0.05 and res_type1.f_agg < 0.05
    assert res_type1.belnap_state == BelnapAtom.UNKNOWN
    assert res_type1.rag_action == RAGControllerAction.EPISTEMIC_ABSTENTION

    # Case B: Type II Modifier Distractor ("€ 500 inclusief BTW" vs "€ 500 exclusief BTW")
    u_incl_vat = (0.80 * x_domain + 0.60 * delta_pol)
    v_excl_vat = (0.80 * x_domain - 0.60 * delta_pol)
    v_incl_vat = (0.80 * x_domain + 0.60 * delta_pol)

    # Matching modifier ("incl. BTW" vs "incl. BTW") -> TRUE (1, 0)
    res_match = proj.verify_claim(u_incl_vat, [v_incl_vat])
    assert res_match.source_evaluations[0].gamma_pol == pytest.approx(0.36, abs=1e-6)
    assert res_match.belnap_state == BelnapAtom.TRUE
    assert res_match.rag_action == RAGControllerAction.AFFIRMATIVE_GENERATION
    assert res_match.policy_action == VisualPolicyAction.EXECUTE

    # Opposite modifier ("incl. BTW" vs "excl. BTW") -> Flips zero-shot to FALSE (0, 1)!
    res_type2 = proj.verify_claim(u_incl_vat, [v_excl_vat])
    assert res_type2.source_evaluations[0].gamma_pol == pytest.approx(-0.36, abs=1e-6)
    assert res_type2.f_agg > 0.75 and res_type2.t_agg < 0.25
    assert res_type2.belnap_state == BelnapAtom.FALSE
    assert res_type2.rag_action == RAGControllerAction.CORRECTIVE_REFUTATION
    assert res_type2.policy_action == VisualPolicyAction.ESCALATE

    # Case C: Verify Closed-Form Oblique LEACE De-Projector idempotency: P_LEACE^perp(P_LEACE^perp(x)) == P_LEACE^perp(x)
    X_corpus = rng.standard_normal((120, d))
    # Induce strong anisotropy along first 10 dimensions
    X_corpus[:, :10] *= 5.0
    deproj.fit_covariance_whitening(X_corpus)
    assert deproj.mode == DeprojectionMode.OBLIQUE_LEACE

    x_test = X_corpus[0]
    p1 = deproj.deproject(x_test)
    p2 = deproj.deproject(p1)
    assert np.max(np.abs(p1 - p2)) < 1e-10
    # Verify complete erasure in whitened concept subspace: Q_hat^T W_white P_LEACE^perp x == 0
    erased_proj = deproj.Q_hat_joint.T @ (deproj.W_white @ p1)
    assert np.max(np.abs(erased_proj)) < 1e-10


def test_section4_parameter_budget_5term_loss_and_brier_conformal_calibration():
    """Verifies Section 4:
    - Exact parameter count of Hybrid Polarized Head Phi is 74,247 (< 150,000 budget)
    - 5-term composite loss evaluation (L_focal, L_margin, L_ortho, L_cross, L_cal)
    - Phase-2 Brier temperature calibration and Split Conformal finite-sample coverage >= 1 - alpha.
    """
    proj = PolarizedBelnapProjector(dimensions=256, rank=64, relevance_rank=32)
    budget = proj.parameter_budget_breakdown()

    assert budget["positive_low_rank_factors"] == 32768
    assert budget["negative_low_rank_factors"] == 32768
    assert budget["diagonal_scale_vectors"] == 512
    assert budget["topical_relevance_factor"] == 8193
    assert budget["calibration_bias_polarity_scalars"] == 6
    assert budget["total_parameters"] == 74247
    assert proj.parameter_count == 74247
    assert proj.parameter_count < 150000

    # Construct synthetic multi-source calibration dataset across all 4 Belnap states
    rng = np.random.default_rng(77)
    d = 256
    q_orth, _ = np.linalg.qr(rng.standard_normal((d, 8)))
    x_dom = q_orth[:, 0]
    delta_attr = q_orth[:, 1]
    delta_pol = q_orth[:, 2]
    x_irr = q_orth[:, 3]

    proj.deprojector.register_attribute_anchors(delta_attr, -delta_attr)
    proj.deprojector.register_polarity_anchors(delta_pol, -delta_pol)
    proj.alpha_pol = 4.5

    u_claim = 0.80 * x_dom + 0.40 * delta_attr + 0.44 * delta_pol
    v_support = u_claim.copy()
    v_refute = 0.80 * x_dom + 0.40 * delta_attr - 0.44 * delta_pol
    v_cross = 0.80 * x_dom - 0.55 * delta_attr  # Type I CROSS distractor

    samples = [
        (u_claim, [v_support], BelnapAtom.TRUE),
        (u_claim, [v_refute], BelnapAtom.FALSE),
        (u_claim, [v_support, v_refute], BelnapAtom.CONFLICT),
        (u_claim, [v_cross], BelnapAtom.UNKNOWN),
        (u_claim, [x_irr], BelnapAtom.UNKNOWN),
    ] * 8  # 40 calibration samples

    loss_bd = proj.evaluate_loss(samples, cross_distractors=[(u_claim, v_cross)])
    assert isinstance(loss_bd, LossBreakdown)
    assert loss_bd.l_focal >= 0.0
    assert loss_bd.l_margin >= 0.0
    assert loss_bd.l_ortho >= 0.0
    assert loss_bd.l_cross >= 0.0
    assert loss_bd.l_cal >= 0.0
    assert loss_bd.l_total > 0.0

    # Calibrate temperatures and Split Conformal quantile at alpha = 0.10
    cal_report = proj.calibrate(samples, alpha=0.10, optimize_temperatures=True)
    assert isinstance(cal_report, BelnapCalibrationReport)
    assert cal_report.brier_score_after <= cal_report.brier_score_before + 1e-9
    assert cal_report.empirical_coverage >= 0.90


def test_section5_epistemic_reasoner_and_visual_extractor_integration_and_latency():
    """Verifies Section 5:
    - Direct integration with EpistemicReasoner (TRUE, FALSE, CONFLICT, UNKNOWN forward chaining)
    - VisualSchemaExtractor.verify_rag_claim integration (#3 HallucinationFirewall API)
    - Sub-millisecond CPU latency for multi-source verification.
    """
    rng = np.random.default_rng(123)
    d = 256
    q_orth, _ = np.linalg.qr(rng.standard_normal((d, 6)))
    x_dom = q_orth[:, 0]
    delta_pol = q_orth[:, 1]

    proj = PolarizedBelnapProjector(dimensions=d, alpha_pol=6.5)
    proj.deprojector.register_polarity_anchors(delta_pol, -delta_pol)

    u_claim = 0.80 * x_dom + 0.60 * delta_pol
    v_support = u_claim.copy()
    v_refute = 0.80 * x_dom - 0.60 * delta_pol

    reasoner = EpistemicReasoner()
    # Multi-source conflict: Source A supports, Source B refutes -> asserts CONFLICT into EpistemicReasoner
    res_conflict = proj.verify_and_assert(
        entity="factuur_btw_status",
        u_claim=u_claim,
        v_sources=[v_support, v_refute],
        reasoner=reasoner,
    )
    assert res_conflict.belnap_state == BelnapAtom.CONFLICT
    assert res_conflict.rag_action == RAGControllerAction.CONFLICT_EXPOSURE
    assert res_conflict.policy_action == VisualPolicyAction.CLARIFY
    assert reasoner.get_belief("factuur_btw_status") == "CONFLICT"

    # Benchmark CPU latency (< 1.0 ms for N=5 sources)
    sources_5 = [v_support, v_refute, q_orth[:, 2], q_orth[:, 3], q_orth[:, 4]]
    for _ in range(10):
        proj.verify_claim(u_claim, sources_5)

    t0 = time.perf_counter()
    n_iters = 100
    for _ in range(n_iters):
        proj.verify_claim(u_claim, sources_5)
    avg_ms = ((time.perf_counter() - t0) * 1000.0) / n_iters
    assert avg_ms < 1.0

    # End-to-end VisualSchemaExtractor.verify_rag_claim integration
    extractor = VisualSchemaExtractor(use_spatial=True, use_embeddings=True)
    extractor.embedding_engine._use_fallback = True
    rag_res = extractor.verify_rag_claim(
        claim_text="De maandelijkse huurprijs bedraagt € 1.200 inclusief BTW",
        source_passages=[
            "De maandelijkse huurprijs bedraagt € 1.200 inclusief BTW",
            "De waarborgsom bedraagt € 2.400 eenmalig",
        ],
        attribute_anchor_pairs=[("huurprijs", "waarborgsom")],
        polarity_anchor_pairs=[("inclusief BTW", "exclusief BTW")],
    )
    assert isinstance(rag_res, BelnapVerificationResult)
    assert rag_res.num_sources == 2
    assert rag_res.partition.total_mass == pytest.approx(1.0, abs=1e-6)
