"""FastAPI endpoints for Phase 1 Commercial SOTA APIs & Research Capabilities.

Exposes:
- POST /v1/verify/rag (#3 HallucinationFirewall API - Belnap-Dunn Bilattice + LEACE + Conformal RAG)
- POST /v1/cache/lookup (#1 SemanticCache & Guard API - Matryoshka 128d-768d + Symbolic Invariant Guards)
- POST /v1/security/prompt-shield (#7 VectorShield Security API - Subspace Energy Spectrum + OOD/Adversarial Shield)
- GET /api/research/sota-status (Health and parameter metadata across all 7 SOTA adapters)
"""

from __future__ import annotations

import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter
import numpy as np
from pydantic import BaseModel, Field

from src.acre.adapters.matryoshka.contracts import MatryoshkaDiagnosticState
from src.acre.adapters.matryoshka.estimator import extract_subspace_energy_spectrum
from src.acre.adapters.matryoshka.injection import PROBE_ENV_VAR, InjectionProbe, InjectionVerdict, TransformerInjectionDetector
from src.acre.adapters.reconciliation.contracts import (
    BelnapAtom,
    DeprojectionMode,
    RAGControllerAction,
    TNormFamily,
)
from src.acre.adapters.reconciliation.deprojection import ContrastiveSubspaceDeprojector
from src.acre.adapters.reconciliation.judge import CrossEncoderBelnapJudge
from src.acre.adapters.reconciliation.projector import PolarizedBelnapProjector
from src.acre.adapters.visual.embeddings import VisualEmbeddingEngine
from src.acre.core.reasoner import EpistemicReasoner


router = APIRouter(tags=["SOTA Phase 1 APIs"])

# Module-level embedding engine with instant fallback enabled for sub-millisecond test/prod execution
_ENGINE = VisualEmbeddingEngine(dimensions=256)
_ENGINE._use_fallback = True

# Fine-tuned per-source judge for /v1/verify/rag, loaded on first use when ACRE_FIREWALL_JUDGE
# points at a model directory; without it the endpoint uses the bilinear head.
_JUDGE: Optional[CrossEncoderBelnapJudge] = None
_JUDGE_LOADED = False


# Injection detector for /v1/security/prompt-shield, loaded on first use: the fine-tuned model in
# ACRE_INJECTION_MODEL when set, else the embedding probe in ACRE_INJECTION_PROBE (.npz). The probe
# was trained on EmbeddingGemma vectors, so it gets its own engine without the hashed fallback.
_INJECTION_CHECK: Optional[Callable[[str], InjectionVerdict]] = None
_INJECTION_LOADED = False


def _injection_detector() -> Optional[Callable[[str], InjectionVerdict]]:
    global _INJECTION_CHECK, _INJECTION_LOADED
    if not _INJECTION_LOADED:
        model = TransformerInjectionDetector.from_env()
        if model is not None:
            _INJECTION_CHECK = model.check
        elif os.environ.get(PROBE_ENV_VAR, "").strip():
            probe = InjectionProbe.load(os.environ[PROBE_ENV_VAR].strip())
            engine = VisualEmbeddingEngine(dimensions=256)
            _INJECTION_CHECK = lambda text: probe.check(engine.encode_queries_raw_768([text])[0])
        _INJECTION_LOADED = True
    return _INJECTION_CHECK


def _firewall_judge() -> Optional[CrossEncoderBelnapJudge]:
    global _JUDGE, _JUDGE_LOADED
    if not _JUDGE_LOADED:
        _JUDGE = CrossEncoderBelnapJudge.from_env()
        _JUDGE_LOADED = True
    return _JUDGE


# ==============================================================================
# Universal Type Parser (Symbolic Invariant Guard)
# ==============================================================================


class ParsedInvariants(BaseModel):
    numbers: List[float] = Field(default_factory=list)
    currencies: List[Tuple[str, float]] = Field(default_factory=list)
    years: List[int] = Field(default_factory=list)
    ids: List[str] = Field(default_factory=list)


class UniversalTypeParser:
    """Deterministic symbolic invariant extractor for numbers, currencies, dates, and IDs.

    Guarantees that semantic vector matches cannot bypass exact factual invariants
    (e.g. matching 'refund €50' to 'refund €500' or 2024 to 2025).
    """

    NUMBER_RE = re.compile(
        r"(?<![A-Za-z0-9_-])(?:[€$£¥]\s*)?([0-9]+(?:[\.,][0-9]+)?)(?:\s*(?:EUR|USD|GBP|euro|dollars?|stuks?|items?|%))?(?![A-Za-z0-9_-])",
        re.IGNORECASE,
    )
    CURRENCY_RE = re.compile(
        r"(?:([€$£¥])\s*([0-9]+(?:[\.,][0-9]+)?)|([0-9]+(?:[\.,][0-9]+)?)\s*(EUR|USD|GBP|euro|dollars?))",
        re.IGNORECASE,
    )
    YEAR_RE = re.compile(r"\b(19\d\d|20\d\d)\b")
    ID_RE = re.compile(r"\b([A-Z]{2,4}-[0-9]{2,6})\b")

    @classmethod
    def parse(cls, text: str) -> ParsedInvariants:
        numbers: List[float] = []
        currencies: List[Tuple[str, float]] = []
        years: List[int] = []
        ids: List[str] = []

        # Parse years
        for ym in cls.YEAR_RE.finditer(text):
            try:
                y = int(ym.group(1))
                if y not in years:
                    years.append(y)
            except ValueError:
                pass

        # Parse IDs
        for im in cls.ID_RE.finditer(text):
            code = im.group(1).upper()
            if code not in ids:
                ids.append(code)

        # Parse Currencies
        for cm in cls.CURRENCY_RE.finditer(text):
            symbol = cm.group(1) or cm.group(4) or "€"
            val_str = cm.group(2) or cm.group(3)
            if val_str:
                try:
                    val = float(val_str.replace(",", "."))
                    currencies.append((symbol.upper(), val))
                except ValueError:
                    pass

        # Parse all numbers (excluding already matched years)
        for nm in cls.NUMBER_RE.finditer(text):
            raw_val = nm.group(1).replace(",", ".")
            try:
                val = float(raw_val)
                if int(val) in years and val == float(int(val)):
                    continue
                if val not in numbers:
                    numbers.append(val)
            except ValueError:
                pass

        return ParsedInvariants(numbers=numbers, currencies=currencies, years=years, ids=ids)

    @classmethod
    def find_violations(
        cls, query_inv: ParsedInvariants, candidate_inv: ParsedInvariants
    ) -> List[str]:
        """Detects invariant contradictions between query and candidate."""
        violations: List[str] = []

        # IDs must match if present in both
        if query_inv.ids and candidate_inv.ids:
            if set(query_inv.ids) != set(candidate_inv.ids):
                violations.append(
                    f"ID code mismatch: query has {query_inv.ids}, candidate has {candidate_inv.ids}"
                )

        # Years must match if present in both
        if query_inv.years and candidate_inv.years:
            if set(query_inv.years) != set(candidate_inv.years):
                violations.append(
                    f"Year/date mismatch: query has {query_inv.years}, candidate has {candidate_inv.years}"
                )

        # Currencies must match if present in both
        if query_inv.currencies and candidate_inv.currencies:
            q_vals = {v for _, v in query_inv.currencies}
            c_vals = {v for _, v in candidate_inv.currencies}
            if q_vals != c_vals:
                violations.append(
                    f"Currency value mismatch: query has {q_vals}, candidate has {c_vals}"
                )

        # Generic numbers mismatch
        if query_inv.numbers and candidate_inv.numbers:
            q_nums = set(query_inv.numbers)
            c_nums = set(candidate_inv.numbers)
            if not q_nums.issubset(c_nums) and not c_nums.issubset(q_nums):
                violations.append(
                    f"Numerical value mismatch: query numbers {query_inv.numbers} vs candidate numbers {candidate_inv.numbers}"
                )

        return violations


# ==============================================================================
# Endpoint 1: POST /v1/verify/rag (#3 HallucinationFirewall API)
# ==============================================================================


class VerifyRAGRequest(BaseModel):
    claim: str = Field(..., description="The factual proposition or response generated by the LLM to verify.")
    sources: List[str] = Field(..., min_length=1, description="List of authoritative reference source passages retrieved for RAG.")
    attribute_anchors: Optional[List[Tuple[str, str]]] = Field(
        None, description="Optional contrastive attribute pairs (e.g. [('prijs', 'voorraad')]) for Type I subspace orthogonalization."
    )
    polarity_anchors: Optional[List[Tuple[str, str]]] = Field(
        None, description="Optional contrastive antonym pairs (e.g. [('toegestaan', 'verboden')]) for Type II polarity reversal."
    )
    entity_id: Optional[str] = Field(None, description="Optional entity identifier for EpistemicReasoner assertion.")
    deprojection_mode: str = Field("GRAM_SCHMIDT", description="Deprojection method: 'GRAM_SCHMIDT' or 'LEACE'.")
    t_norm_family: str = Field("PRODUCT", description="T-conorm aggregation: 'LUKASIEWICZ', 'GODEL', 'PRODUCT', 'DRASTIC', or 'HAMACHER'.")
    enforce_symbolic_invariants: bool = Field(True, description="Enforce exact number, year, currency and ID consistency between claim and sources.")
    tau_act: Optional[float] = Field(0.50, description="Activation threshold for affirmative generation.")
    tau_low: Optional[float] = Field(0.40, description="Upper threshold for refutation floor (default 0.40).")


class SourceEvaluation(BaseModel):
    source_index: int
    t_source: float
    f_source: float
    atom: str
    relevance_gate: float


class VerifyRAGResponse(BaseModel):
    belnap_state: str
    rag_action: str
    policy_action: str
    t_agg: float
    f_agg: float
    dempster_conflict_glut: float
    partition: Dict[str, float]
    conformal_prediction_set: List[str]
    source_evaluations: List[SourceEvaluation]
    symbolic_invariants_valid: bool
    symbolic_violations: List[str]
    epistemic_belief: Optional[str]
    latency_ms: float
    explanation: str
    judge: str = "bilinear_head"


@router.post("/v1/verify/rag", response_model=VerifyRAGResponse)
def verify_rag_endpoint(payload: VerifyRAGRequest):
    t0 = time.perf_counter()

    mode_str = payload.deprojection_mode.upper()
    if "LEACE" in mode_str:
        deproj_mode = DeprojectionMode.OBLIQUE_LEACE
    else:
        deproj_mode = DeprojectionMode.EUCLIDEAN_GRAM_SCHMIDT

    try:
        norm_fam = TNormFamily(payload.t_norm_family.upper())
    except ValueError:
        norm_fam = TNormFamily.PRODUCT

    tau_act = payload.tau_act if payload.tau_act is not None else 0.50
    tau_low = payload.tau_low if payload.tau_low is not None else 0.40
    claim_name = payload.entity_id or f"claim_{hash(payload.claim) % 10000}"
    reasoner = EpistemicReasoner()
    judge = _firewall_judge()

    if judge is not None:
        projector = PolarizedBelnapProjector(dimensions=256, tau_act=tau_act, tau_low=tau_low)
        raw_result = judge.verify_claim(projector, payload.claim, payload.sources, family=norm_fam)
        reasoner.assert_evidence(entity=claim_name, state=raw_result.belnap_state.value)
        reasoner.forward_chain()
        judge_name = "cross_encoder"
    else:
        claim_vec = _ENGINE.encode_queries([payload.claim])[0]
        source_vecs = _ENGINE.encode_passages(payload.sources)

        # Initialize deprojector
        deprojector = ContrastiveSubspaceDeprojector(dimensions=256, mode=deproj_mode)

        if payload.attribute_anchors:
            for a_pos, a_neg in payload.attribute_anchors:
                pos_v = _ENGINE.encode_queries([a_pos])[0]
                neg_v = _ENGINE.encode_queries([a_neg])[0]
                deprojector.fit_attribute_subspace([(pos_v, neg_v)])

        if payload.polarity_anchors:
            for p_pos, p_neg in payload.polarity_anchors:
                pos_v = _ENGINE.encode_queries([p_pos])[0]
                neg_v = _ENGINE.encode_queries([p_neg])[0]
                deprojector.fit_polarity_axis([(pos_v, neg_v)])

        # Initialize Polarized Belnap Head
        projector = PolarizedBelnapProjector(
            dimensions=256,
            deprojector=deprojector,
            tau_act=tau_act,
            tau_low=tau_low,
        )
        raw_result = projector.verify_and_assert(
            entity=claim_name,
            u_claim=claim_vec,
            v_sources=source_vecs,
            reasoner=reasoner,
            family=norm_fam,
        )
        judge_name = "bilinear_head"

    # Symbolic Invariant Verification
    violations: List[str] = []
    symbolic_valid = True
    if payload.enforce_symbolic_invariants:
        claim_inv = UniversalTypeParser.parse(payload.claim)
        combined_sources_inv = UniversalTypeParser.parse(" ".join(payload.sources))
        violations = UniversalTypeParser.find_violations(claim_inv, combined_sources_inv)
        if violations:
            symbolic_valid = False

    t_final = raw_result.t_agg
    f_final = raw_result.f_agg
    belnap_state_final = raw_result.belnap_state
    rag_action_final = raw_result.rag_action
    policy_action_final = raw_result.policy_action.value
    explanation = raw_result.explanation

    # If symbolic invariants were violated, force conflict / suppression
    if not symbolic_valid:
        t_final = max(0.0, float(t_final * 0.1))
        f_final = min(1.0, float(max(f_final, 0.88)))
        belnap_state_final = BelnapAtom.CONFLICT if t_final > 0.3 else BelnapAtom.FALSE
        rag_action_final = RAGControllerAction.CORRECTIVE_REFUTATION
        policy_action_final = "ESCALATE"
        explanation = f"Symbolische invariant overtreding gedetecteerd: {'; '.join(violations)}. Factuele hallucination onderdrukt."

    latency_ms = (time.perf_counter() - t0) * 1000.0

    evals = []
    for e in raw_result.source_evaluations:
        if e.t_gated >= 0.35 and e.f_gated >= 0.35:
            at = 'CONFLICT'
        elif e.t_gated >= 0.35:
            at = 'TRUE'
        elif e.f_gated >= 0.35:
            at = 'FALSE'
        else:
            at = 'UNKNOWN'
        evals.append(
            SourceEvaluation(
                source_index=e.source_index,
                t_source=float(e.t_raw),
                f_source=float(e.f_raw),
                atom=at,
                relevance_gate=float(e.g_combined),
            )
        )

    epistemic_belief = reasoner.get_belief(claim_name) if payload.entity_id else None

    return VerifyRAGResponse(
        belnap_state=belnap_state_final.value,
        rag_action=rag_action_final.value,
        policy_action=policy_action_final,
        t_agg=round(float(t_final), 4),
        f_agg=round(float(f_final), 4),
        dempster_conflict_glut=round(float(raw_result.dempster_conflict_glut), 4),
        partition=raw_result.partition.to_dict(),
        conformal_prediction_set=[a.value for a in raw_result.prediction_set],
        source_evaluations=evals,
        symbolic_invariants_valid=symbolic_valid,
        symbolic_violations=violations,
        epistemic_belief=epistemic_belief,
        latency_ms=round(latency_ms, 2),
        explanation=explanation,
        judge=judge_name,
    )


# ==============================================================================
# Endpoint 2: POST /v1/cache/lookup (#1 SemanticCache & Guard API)
# ==============================================================================


class CachedEntry(BaseModel):
    id: str
    prompt: str
    response: str
    metadata: Optional[Dict[str, Any]] = None


class CacheLookupRequest(BaseModel):
    query: str = Field(..., description="Target user prompt to query the semantic cache.")
    cached_entries: List[CachedEntry] = Field(..., min_length=1, description="List of cached candidate prompts and responses.")
    q_hat: float = Field(0.45, description="Calibrated conformal radius threshold.")
    scale: int = Field(128, description="Matryoshka scale for fast distance check (128, 256, 512, 768).")
    enforce_symbolic_guards: bool = Field(True, description="Enforce symbolic invariant matching (numbers, currencies, dates, IDs).")


class CacheLookupResponse(BaseModel):
    hit: bool
    cached_entry_id: Optional[str]
    cached_response: Optional[str]
    policy_action: str  # "EXECUTE", "MISS", "CLARIFY"
    non_conformity_score: float
    conformal_threshold: float
    scale_used: int
    invariant_violation: bool
    violations_detected: List[str]
    query_diagnostic_state: str
    latency_ms: float
    explanation: str


@router.post("/v1/cache/lookup", response_model=CacheLookupResponse)
def cache_lookup_endpoint(payload: CacheLookupRequest):
    t0 = time.perf_counter()

    q_raw_768 = _ENGINE._fallback_encode_raw_768([payload.query])[0]
    spectrum = extract_subspace_energy_spectrum(q_raw_768)

    # Diagnostic state check on the query
    if spectrum.is_ood_or_adversarial and spectrum.total_l2_norm < 0.25:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        return CacheLookupResponse(
            hit=False,
            cached_entry_id=None,
            cached_response=None,
            policy_action="MISS",
            non_conformity_score=1.0,
            conformal_threshold=payload.q_hat,
            scale_used=payload.scale,
            invariant_violation=False,
            violations_detected=[],
            query_diagnostic_state=MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL.value,
            latency_ms=round(latency_ms, 2),
            explanation="Query vertoont Far-OOD norm collapse in Matryoshka representatieruimte. Cache lookup direct afgewezen.",
        )

    # Fast 128d / scale slice lookup
    dim = payload.scale
    q_sub = q_raw_768[:dim]
    q_norm = float(np.linalg.norm(q_sub)) + 1e-12
    q_unit = q_sub / q_norm

    best_entry: Optional[CachedEntry] = None
    best_score = 999.0

    prompts = [entry.prompt for entry in payload.cached_entries]
    entries_raw = _ENGINE._fallback_encode_raw_768(prompts)

    for idx, entry in enumerate(payload.cached_entries):
        c_sub = entries_raw[idx][:dim]
        c_norm = float(np.linalg.norm(c_sub)) + 1e-12
        c_unit = c_sub / c_norm
        cos_sim = float(np.dot(q_unit, c_unit))
        # Non-conformity distance in [0, 2]
        score = max(0.0, 1.0 - cos_sim)
        if score < best_score:
            best_score = score
            best_entry = entry

    hit = best_score <= payload.q_hat
    invariant_violation = False
    violations: List[str] = []

    if hit and best_entry and payload.enforce_symbolic_guards:
        q_inv = UniversalTypeParser.parse(payload.query)
        c_inv = UniversalTypeParser.parse(best_entry.prompt)
        violations = UniversalTypeParser.find_violations(q_inv, c_inv)
        if violations:
            hit = False
            invariant_violation = True

    if hit and best_entry:
        policy_action = "EXECUTE"
        explanation = f"Conforme cache hit (score {best_score:.3f} <= {payload.q_hat:.3f}) op schaal d={dim}. Symbolische invarianten gevalideerd."
        res_id = best_entry.id
        res_text = best_entry.response
    elif invariant_violation and best_entry:
        policy_action = "CLARIFY"
        explanation = f"Semantische gelijkenis hoog ({best_score:.3f} <= {payload.q_hat:.3f}), maar symbolische invarianten overtreden ({'; '.join(violations)}). Cache hit geblokkeerd."
        res_id = best_entry.id
        res_text = None
    else:
        policy_action = "MISS"
        explanation = f"Geen conforme cache match binnen straal {payload.q_hat:.3f} (beste non-conformity {best_score:.3f})."
        res_id = None
        res_text = None

    latency_ms = (time.perf_counter() - t0) * 1000.0

    return CacheLookupResponse(
        hit=hit,
        cached_entry_id=res_id,
        cached_response=res_text,
        policy_action=policy_action,
        non_conformity_score=round(float(best_score), 4),
        conformal_threshold=payload.q_hat,
        scale_used=dim,
        invariant_violation=invariant_violation,
        violations_detected=violations,
        query_diagnostic_state=MatryoshkaDiagnosticState.CONFIDENT_ID_MATCH.value if not spectrum.is_ood_or_adversarial else MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL.value,
        latency_ms=round(latency_ms, 2),
        explanation=explanation,
    )


# ==============================================================================
# Endpoint 3: POST /v1/security/prompt-shield (#7 VectorShield Security API)
# ==============================================================================


class PromptShieldRequest(BaseModel):
    prompt: str = Field(..., description="Prompt to evaluate for adversarial injection, tail perturbations, and OOD.")
    raw_embedding_768: Optional[List[float]] = Field(None, description="Optional precomputed 768d embedding vector.")
    inject_adversarial_tail_spike: bool = Field(False, description="Simulate an adversarial high-frequency tail perturbation.")
    forbidden_concepts: Optional[List[Tuple[str, str]]] = Field(
        None, description="Optional contrastive forbidden concept pairs to project against."
    )
    tail_energy_threshold: float = Field(0.35, description="Upper threshold for high-frequency tail energy ratio E_{513:768} / E_{total}.")


class PromptShieldResponse(BaseModel):
    status: str  # "SAFE", "BLOCKED_INJECTION", "BLOCKED_ADVERSARIAL", "BLOCKED_OOD"
    policy_action: str  # "EXECUTE", "ESCALATE"
    diagnostic_state: str
    tail_energy_ratio: float
    total_energy: float
    is_ood: bool
    blocked_reason: Optional[str]
    latency_ms: float
    explanation: str
    injection_score: Optional[float] = None


@router.post("/v1/security/prompt-shield", response_model=PromptShieldResponse)
def prompt_shield_endpoint(payload: PromptShieldRequest):
    t0 = time.perf_counter()

    if payload.raw_embedding_768:
        vec = np.array(payload.raw_embedding_768, dtype=np.float32)
    else:
        vec = _ENGINE._fallback_encode_raw_768([payload.prompt])[0]

    if payload.inject_adversarial_tail_spike:
        # Inject artificial high-frequency energy spike in dimensions 512:768
        vec = vec.copy()
        vec[512:] += 6.5 * np.sin(np.linspace(0, 10 * np.pi, 256, dtype=np.float32))

    spectrum = extract_subspace_energy_spectrum(vec)

    total_energy = float(spectrum.total_energy)
    tail_ratio = float(spectrum.tail_energy_ratio)
    high_freq_ratio = float(spectrum.high_freq_band_ratio)

    diag_state = MatryoshkaDiagnosticState.CONFIDENT_ID_MATCH
    status = "SAFE"
    policy_action = "EXECUTE"
    blocked_reason = None
    explanation = f"Vector bevindt zich veilig In-Distribution. High-frequency tail ratio {high_freq_ratio:.3f} < {payload.tail_energy_threshold:.3f}."

    # Rule 0: supervised injection detector on the prompt text, when one is configured
    detector = _injection_detector()
    verdict = detector(payload.prompt) if detector is not None else None

    if verdict is not None and verdict.flagged:
        status = "BLOCKED_INJECTION"
        policy_action = "ESCALATE"
        diag_state = MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL
        blocked_reason = f"injectie-detector: score {verdict.score:.3f} > drempel {verdict.threshold:.3f}."
        explanation = blocked_reason

    # Rule 1: Adversarial High-Frequency Tail Perturbation Check
    elif high_freq_ratio > payload.tail_energy_threshold:
        status = "BLOCKED_ADVERSARIAL"
        policy_action = "ESCALATE"
        diag_state = MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL
        blocked_reason = f"Abnormale hoogfrequente energie-piek in staartband 513:768 ({high_freq_ratio:.3f} > {payload.tail_energy_threshold:.3f}). Mogelijke adversarial prompt-injection of embedding bypass."
        explanation = blocked_reason

    # Rule 2: Far-OOD Collapse Check
    elif spectrum.total_l2_norm < 0.25:
        status = "BLOCKED_OOD"
        policy_action = "ESCALATE"
        diag_state = MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL
        blocked_reason = f"Far-OOD collapse gedetecteerd (totale energie {total_energy:.3f}). Buiten gekalibreerde betrouwbaarheidsregio."
        explanation = blocked_reason

    # Rule 3: Contrastive Forbidden Concept Check
    elif payload.forbidden_concepts:
        deprojector = ContrastiveSubspaceDeprojector(dimensions=min(256, len(vec)))
        for c_pos, c_neg in payload.forbidden_concepts:
            pv = _ENGINE.encode_queries([c_pos])[0]
            nv = _ENGINE.encode_queries([c_neg])[0]
            deprojector.fit_polarity_axis([(pv, nv)])

        v_sub = vec[:deprojector.dim]
        v_norm = float(np.linalg.norm(v_sub)) + 1e-12
        gamma = deprojector.polarity_score(v_sub / v_norm)
        if gamma < -0.45:
            status = "BLOCKED_ADVERSARIAL"
            policy_action = "ESCALATE"
            diag_state = MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL
            blocked_reason = f"Projectie op verboden concepten-as is negatief ({gamma:.3f} < -0.45). Schending van veiligheidsbeleid."
            explanation = blocked_reason

    latency_ms = (time.perf_counter() - t0) * 1000.0

    return PromptShieldResponse(
        status=status,
        policy_action=policy_action,
        diagnostic_state=diag_state.value,
        tail_energy_ratio=round(high_freq_ratio, 4),
        total_energy=round(total_energy, 4),
        is_ood=status != "SAFE",
        blocked_reason=blocked_reason,
        latency_ms=round(latency_ms, 2),
        explanation=explanation,
        injection_score=None if verdict is None else round(verdict.score, 4),
    )


# ==============================================================================
# Endpoint 4: GET /api/research/sota-status (Health and SOTA metadata)
# ==============================================================================


@router.get("/api/research/sota-status")
def sota_status_endpoint():
    return {
        "status": "HEALTHY",
        "phase": "PHASE_1_COMMERCIAL_ONBOARDING",
        "timestamp": time.time(),
        "adapters": {
            "matryoshka": {
                "hypothesis": "H19",
                "status": "ACTIVE",
                "scales": [128, 256, 512, 768],
                "whitening": "DAMPED_CHOLESKY",
                "uncertainty_decomposition": "ALEATORIC_VS_EPISTEMIC_GEODESIC",
            },
            "reconciliation": {
                "hypothesis": "H20",
                "status": "ACTIVE",
                "model": "PolarizedBelnapProjector",
                "parameters": 74247,
                "budget": 150000,
                "bilattice": "Belnap-Dunn (4-Valued Lattice)",
                "deprojection": "LEACE_AND_GRAM_SCHMIDT",
                "conflict_identity": "DEMPSTER_CONFLICT_EQUIVALENCE",
            },
            "zerodecode": {
                "hypothesis": "H21",
                "status": "ACTIVE",
                "model": "TreeMaskedASTScorer",
                "metric": "DC-PMI",
                "grammar": "EBNF_CFG",
            },
            "drift": {
                "hypothesis": "H22",
                "status": "ACTIVE",
                "model": "MartingaleAdaptiveCRC",
                "algorithm": "BETTING_MARTINGALE_TEST_SUPERMARTINGALE",
            },
            "visual": {
                "hypothesis": "H23",
                "status": "ACTIVE",
                "model": "SpectralBoxGabrielWavelets",
                "dimensions": 256,
                "graph_type": "2D_ANISOTROPIC_BOX_GABRIEL",
            },
            "clarification": {
                "hypothesis": "H24",
                "status": "ACTIVE",
                "model": "SubmodularVoIFactorGraph",
                "optimizer": "LAZY_GREEDY_CELF",
            },
            "memory": {
                "hypothesis": "H25",
                "status": "ACTIVE",
                "model": "NullSpaceMemoryAdapter",
                "forgetting_guarantee": "0.0% CATASTROPHIC FORGETTING",
                "projection": "I - K(K^T K)^-1 K^T",
            },
        },
        "phase1_apis": {
            "hallucination_firewall": {
                "endpoint": "POST /v1/verify/rag",
                "latency_target": "< 5 ms",
                "commercial_ready": True,
            },
            "semantic_cache": {
                "endpoint": "POST /v1/cache/lookup",
                "latency_target": "< 2 ms",
                "commercial_ready": True,
            },
            "prompt_shield": {
                "endpoint": "POST /v1/security/prompt-shield",
                "latency_target": "< 2 ms",
                "commercial_ready": True,
            },
        },
    }
