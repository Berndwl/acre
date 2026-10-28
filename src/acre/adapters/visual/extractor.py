"""ACRE Adapters: Visual - Neuro-Symbolic Visual Schema Extractor.

Fuses Universal Primitive Types + 2D Spatial Geometry + Asymmetric Q&A Embeddings
with ACRE Conformal Epistemic Risk Governance.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence, Tuple
import numpy as np

if TYPE_CHECKING:
    from src.acre.adapters.memory.nullspace import NullSpaceMemoryAdapter
    from src.acre.adapters.memory.contracts import MemoryUpdateReport
    from src.acre.adapters.matryoshka.contracts import MatryoshkaInferenceResult
    from src.acre.adapters.reconciliation.contracts import BelnapVerificationResult
    from src.acre.adapters.reconciliation.projector import PolarizedBelnapProjector

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.visual.contracts import (
    BoundingBox,
    VisualElement,
    UniversalPrimitiveType,
    TargetFieldContract,
    VisualPolicyAction,
    VisualExtractionDecision,
    VisualExtractionReport,
)
from src.acre.adapters.visual.primitives import UniversalTypeParser
from src.acre.adapters.visual.spatial import SpatialLayoutEngine
from src.acre.adapters.visual.embeddings import VisualEmbeddingEngine


# Standard Pre-built Schemas
REAL_ESTATE_SCHEMA: List[TargetFieldContract] = [
    TargetFieldContract(
        field_name="vraagprijs",
        primitive_type=UniversalPrimitiveType.CURRENCY,
        instruction_prompt="Vind het exacte te betalen geldbedrag, de koopprijs of de maandelijkse huurprijs",
        label_hints=["vraagprijs", "prijs", "huurprijs", "koopprijs", "price", "tarief", "kosten", "bedrag"],
        description="Monetair bedrag van de transactie",
        execute_threshold=0.62,
    ),
    TargetFieldContract(
        field_name="woonoppervlakte",
        primitive_type=UniversalPrimitiveType.AREA,
        instruction_prompt="Vind het aantal vierkante meters woonoppervlakte of leefruimte van het pand",
        label_hints=["woonoppervlakte", "woonoppervlak", "oppervlakte", "living area", "surface", "formaat"],
        description="Grootte in vierkante meters (m²)",
        execute_threshold=0.60,
    ),
    TargetFieldContract(
        field_name="energielabel",
        primitive_type=UniversalPrimitiveType.RATING_CODE,
        instruction_prompt="Vind de officiële energielabel-letter (A++++ tot en met G) van het energiecertificaat",
        label_hints=["energielabel", "energie", "energy label", "epc", "label"],
        description="Energielabel classificatie (A t/m G)",
        execute_threshold=0.65,
    ),
    TargetFieldContract(
        field_name="kamers",
        primitive_type=UniversalPrimitiveType.COUNT,
        instruction_prompt="Vind het aantal kamers of slaapkamers in de woning",
        label_hints=["kamers", "aantal kamers", "slaapkamers", "rooms", "bedrooms", "pieces"],
        description="Aantal kamers of slaapkamers",
        execute_threshold=0.58,
    ),
    TargetFieldContract(
        field_name="bouwjaar",
        primitive_type=UniversalPrimitiveType.YEAR,
        instruction_prompt="Vind het 4-cijferige constructiejaar of bouwjaar waarin het pand werd gebouwd",
        label_hints=["bouwjaar", "jaar", "year built", "built", "constructiejaar"],
        description="Historisch jaartal van constructie",
        execute_threshold=0.65,
    ),
    TargetFieldContract(
        field_name="adres",
        primitive_type=UniversalPrimitiveType.ADDRESS,
        instruction_prompt="Vind het officiële straatadres inclusief huisnummer en eventuele postcode van het pand",
        label_hints=["adres", "locatie", "straat", "address", "location"],
        description="Locatieadres en straatnaam",
        execute_threshold=0.55,
    ),
]


class VisualSchemaExtractor:
    """Production-grade visual schema extractor for web and document pages."""

    def __init__(
        self,
        use_spatial: bool = True,
        use_embeddings: bool = True,
        use_spectral_diffusion: bool = True,
        default_execute_threshold: float = 0.60,
        default_ambiguity_margin: float = 0.08,
        memory_adapter: Optional["NullSpaceMemoryAdapter"] = None,
    ):
        self.use_spatial = use_spatial
        self.use_embeddings = use_embeddings
        self.use_spectral_diffusion = use_spectral_diffusion
        self.default_execute_threshold = default_execute_threshold
        self.default_ambiguity_margin = default_ambiguity_margin
        self.memory_adapter = memory_adapter

        self.spatial_engine = SpatialLayoutEngine()
        self.embedding_engine = VisualEmbeddingEngine(dimensions=256)

    def evaluate_matryoshka_candidates(
        self,
        instruction_prompt: str,
        candidate_texts: Sequence[str],
        q_hat: float = 0.65,
        beta_geo: float = 0.30,
        beta_energy: float = 0.15,
    ) -> "MatryoshkaInferenceResult":
        """Evaluates candidate texts against a query instruction using 768d Matryoshka
        Geodesic Conformal Uncertainty & Subspace Energy Spectrum in < 0.5 ms CPU time.
        """
        from src.acre.adapters.matryoshka.estimator import MatryoshkaConformalEstimator

        q_raw_768 = self.embedding_engine.encode_queries_raw_768([instruction_prompt])[0]
        p_raw_768 = self.embedding_engine.encode_passages_raw_768(list(candidate_texts))
        estimator = MatryoshkaConformalEstimator(
            prototypes_768=p_raw_768,
            beta_geo=beta_geo,
            beta_energy=beta_energy,
        )
        estimator.q_hat = q_hat
        return estimator.evaluate(q_raw_768, include_chain_diagnostics=True)

    def verify_rag_claim(
        self,
        claim_text: str,
        source_passages: Sequence[str],
        projector: Optional["PolarizedBelnapProjector"] = None,
        attribute_anchor_pairs: Optional[Sequence[Tuple[str, str]]] = None,
        polarity_anchor_pairs: Optional[Sequence[Tuple[str, str]]] = None,
    ) -> "BelnapVerificationResult":
        """Verifies a RAG claim against N source passages using Polarized Bilinear Belnap-Dunn
        projections and Zero-Shot Contrastive De-Projection (#3 HallucinationFirewall API).
        """
        from src.acre.adapters.reconciliation.projector import PolarizedBelnapProjector

        active_proj = projector or PolarizedBelnapProjector(dimensions=self.embedding_engine.dimensions)

        if attribute_anchor_pairs:
            pos_texts = [p[0] for p in attribute_anchor_pairs]
            neg_texts = [p[1] for p in attribute_anchor_pairs]
            pos_vecs = self.embedding_engine.encode_passages(pos_texts)
            neg_vecs = self.embedding_engine.encode_passages(neg_texts)
            active_proj.deprojector.register_attribute_anchors(pos_vecs, neg_vecs)

        if polarity_anchor_pairs:
            pos_texts = [p[0] for p in polarity_anchor_pairs]
            neg_texts = [p[1] for p in polarity_anchor_pairs]
            pos_vecs = self.embedding_engine.encode_passages(pos_texts)
            neg_vecs = self.embedding_engine.encode_passages(neg_texts)
            active_proj.deprojector.register_polarity_anchors(pos_vecs, neg_vecs)

        u_claim = self.embedding_engine.encode_queries([claim_text])[0]
        v_sources = self.embedding_engine.encode_passages(list(source_passages))
        return active_proj.verify_claim(u_claim, v_sources)

    def adapt_from_correction(
        self,
        instruction_prompt: str,
        correct_element_text: str,
        correction_id: str = "visual_correction",
        target_score: float = 1.0,
        negative_element_texts: Optional[Sequence[str]] = None,
        negative_score: float = -1.0,
    ) -> "MemoryUpdateReport":
        """Applies a closed-form Null-Space rank-1/K correction for a visual schema field."""
        if self.memory_adapter is None:
            from src.acre.adapters.memory.nullspace import NullSpaceMemoryAdapter
            self.memory_adapter = NullSpaceMemoryAdapter(dimensions=self.embedding_engine.dimensions)

        from src.acre.adapters.memory.contracts import CorrectionSample
        q_vec = self.embedding_engine.encode_queries([instruction_prompt])[0]
        p_vec = self.embedding_engine.encode_passages([correct_element_text])[0]
        samples = [
            CorrectionSample(
                correction_id=correction_id,
                u_new=q_vec,
                v_target=p_vec,
                y_target=target_score,
            )
        ]
        if negative_element_texts:
            neg_vecs = self.embedding_engine.encode_passages(list(negative_element_texts))
            for idx, neg_vec in enumerate(neg_vecs):
                samples.append(
                    CorrectionSample(
                        correction_id=f"{correction_id}_neg_{idx}",
                        u_new=q_vec,
                        v_target=neg_vec,
                        y_target=negative_score,
                    )
                )
        return self.memory_adapter.update_batch(samples, protect_new_in_basis=True)

    def create_active_sensing_planner(
        self,
        nodes: Sequence["SchemaFieldNode"],
        actions: Sequence["MultimodalSensingAction"],
        time_budget_ms: float = 800.0,
        human_budget: float = 10.0,
        tau_conflict: float = 0.25,
        tau_gate: float = 0.25,
    ) -> "PCDAGActiveSensePlanner":
        """Constructs a PC-DAG-ActiveSense planner over a hierarchical extraction DAG (Direction #24 & H10)."""
        from src.acre.adapters.clarification import CredalFactorDAG, PCDAGActiveSensePlanner

        dag = CredalFactorDAG(list(nodes), tau_conflict=tau_conflict)
        return PCDAGActiveSensePlanner(
            dag=dag,
            actions=list(actions),
            time_budget_ms=time_budget_ms,
            human_budget=human_budget,
            tau_gate=tau_gate,
        )

    def extract(
        self,
        elements: Sequence[VisualElement | Dict[str, Any]],
        schema: Optional[Sequence[TargetFieldContract]] = None,
        document_uri: str = "document://visual",
    ) -> VisualExtractionReport:
        """Extracts all target schema fields from the given visual elements with ACRE governance actions."""
        # Convert dicts if necessary
        typed_elements: List[VisualElement] = [
            e if isinstance(e, VisualElement) else VisualElement.from_dict(e)
            for e in elements
        ]

        active_schema = schema or REAL_ESTATE_SCHEMA

        # Precompute query embeddings if enabled
        query_embeddings = None
        if self.use_embeddings:
            prompts = [f.instruction_prompt for f in active_schema]
            query_embeddings = self.embedding_engine.encode_queries(prompts)

        # Precompute anisotropic spectral diffusion state (Box-Aware Gabriel + Bessel-Chebyshev)
        spectral_state = None
        if self.use_spatial and self.use_spectral_diffusion and len(typed_elements) > 1:
            element_texts = [e.text for e in typed_elements]
            if self.use_embeddings:
                passage_embeddings = self.embedding_engine.encode_passages(element_texts)
            else:
                passage_embeddings = self.embedding_engine._fallback_encode(element_texts)
            spectral_state = self.spatial_engine.spectral_engine.diffuse(
                typed_elements, passage_embeddings, use_source_gating=True
            )

        decisions: Dict[str, VisualExtractionDecision] = {}
        execute_count = 0
        clarify_count = 0
        escalate_count = 0

        for idx, field_contract in enumerate(active_schema):
            query_vec = query_embeddings[idx] if query_embeddings is not None else None
            decision = self._extract_field(
                field_contract=field_contract,
                elements=typed_elements,
                query_vec=query_vec,
                spectral_state=spectral_state,
            )
            decisions[field_contract.field_name] = decision

            if decision.policy_action == VisualPolicyAction.EXECUTE:
                execute_count += 1
            elif decision.policy_action == VisualPolicyAction.CLARIFY:
                clarify_count += 1
            else:
                escalate_count += 1

        return VisualExtractionReport(
            document_uri=document_uri,
            fields=decisions,
            total_elements=len(typed_elements),
            execute_count=execute_count,
            clarify_count=clarify_count,
            escalate_count=escalate_count,
        )

    def _extract_field(
        self,
        field_contract: TargetFieldContract,
        elements: List[VisualElement],
        query_vec: Optional[np.ndarray],
        spectral_state: Optional[Any] = None,
    ) -> VisualExtractionDecision:
        """Evaluates candidates for a single target field."""
        # Step 1: Identify Label elements
        label_elements = [
            e for e in elements
            if any(h in e.text.lower() for h in field_contract.label_hints)
        ]

        label_anchor_vec: Optional[np.ndarray] = None
        if spectral_state is not None and label_elements:
            matched_texts = " ".join(e.text for e in label_elements)
            if self.use_embeddings:
                label_anchor_vec = self.embedding_engine.encode_passages([matched_texts])[0]
            else:
                label_anchor_vec = self.embedding_engine._fallback_encode([matched_texts])[0]

        # Step 2: Score all candidate value elements
        candidates_scored: List[Tuple[float, VisualElement, str]] = []

        for idx_el, el in enumerate(elements):
            type_compat = UniversalTypeParser.evaluate_type_compatibility(
                el.text, field_contract.primitive_type
            )
            if type_compat <= 0.0:
                continue

            # Spatial Score (Geometric + Anisotropic Spectral Resonance)
            spatial_score = 0.5  # Neutral default when no explicit label exists
            if self.use_spatial and label_elements:
                _, best_spatial = self.spatial_engine.find_nearest_label(el, label_elements)
                if best_spatial > 0:
                    spatial_score = best_spatial

                if spectral_state is not None and label_anchor_vec is not None:
                    res_x = self.spatial_engine.spectral_engine.score_cell_resonance(
                        spectral_state, idx_el, row_query_vec=label_anchor_vec
                    )
                    res_y = self.spatial_engine.spectral_engine.score_cell_resonance(
                        spectral_state, idx_el, col_query_vec=label_anchor_vec
                    )
                    spectral_resonance = max(res_x, res_y)
                    spatial_score = 0.55 * spatial_score + 0.45 * spectral_resonance

            # Semantic Score
            semantic_score = 0.5
            if self.use_embeddings and query_vec is not None:
                if spectral_state is not None:
                    passage_vec = spectral_state.X_initial[idx_el]
                else:
                    passage_vec = self.embedding_engine.encode_passages([el.text])[0]
                if self.memory_adapter is not None:
                    raw_bilinear = self.memory_adapter.predict(query_vec, passage_vec)
                    semantic_score = max(0.0, min(1.0, (raw_bilinear + 1.0) / 2.0))
                else:
                    semantic_score = self.embedding_engine.compute_similarity(query_vec, passage_vec)

            # Combined Confidence
            # Type adherence (40%) + Semantic Instruction Match (35%) + Spatial Layout (25%)
            if label_elements:
                combined_confidence = (
                    0.35 * type_compat + 0.35 * semantic_score + 0.30 * spatial_score
                )
            else:
                # No explicit label found on page/card; rely on strong type and semantic match
                combined_confidence = 0.55 * type_compat + 0.45 * semantic_score

            clean_val = UniversalTypeParser.clean_value(el.text, field_contract.primitive_type)
            candidates_scored.append((combined_confidence, el, clean_val))

        # Step 3: Handle No Candidates -> ESCALATE (Hallucination-free)
        if not candidates_scored:
            return VisualExtractionDecision(
                field_name=field_contract.field_name,
                value="Niet aangetroffen op deze pagina",
                candidate_element_id=None,
                bbox=None,
                confidence=0.0,
                margin=0.0,
                policy_action=VisualPolicyAction.ESCALATE,
                primitive_type=field_contract.primitive_type,
                epistemic_status=EpistemicStatus.UNRESOLVED,
                explanation="Geen enkel visueel element voldeed aan de syntactische en semantische type-eisen.",
            )

        # Sort descending by combined confidence
        candidates_scored.sort(key=lambda x: x[0], reverse=True)
        top_conf, top_el, top_val = candidates_scored[0]

        # Compute margin to second best
        if len(candidates_scored) > 1:
            margin = top_conf - candidates_scored[1][0]
        else:
            margin = 0.50

        # Step 4: ACRE Decision Governance
        exec_thresh = field_contract.execute_threshold or self.default_execute_threshold
        amb_margin = field_contract.ambiguity_margin or self.default_ambiguity_margin

        # If top confidence is below minimal acceptance floor (0.35)
        if top_conf < 0.35:
            action = VisualPolicyAction.ESCALATE
            status = EpistemicStatus.REJECTED
            explanation = f"Confidence {top_conf:.2f} is te laag voor betrouwbare extractie."
        elif top_conf >= exec_thresh and margin >= amb_margin:
            action = VisualPolicyAction.EXECUTE
            status = EpistemicStatus.OBSERVED
            explanation = f"Hoge confidence ({top_conf:.2f}) en veilige marge ({margin:.2f}). Direct geaccepteerd."
        else:
            action = VisualPolicyAction.CLARIFY
            status = EpistemicStatus.HYPOTHESIZED
            explanation = f"Confidence {top_conf:.2f} of marge {margin:.2f} vereist menselijke validatie of contextverrijking."

        return VisualExtractionDecision(
            field_name=field_contract.field_name,
            value=top_val,
            candidate_element_id=top_el.id,
            bbox=top_el.bbox,
            confidence=top_conf,
            margin=margin,
            policy_action=action,
            primitive_type=field_contract.primitive_type,
            epistemic_status=status,
            explanation=explanation,
        )
