"""
ACRE Research Track 1 Follow-up: Universal Neuro-Symbolic Schema Extractor.

Bridges the Semantic Topic vs. Value-Instance Gap without site-specific rules using:
1. Universal Primitive Types (Currency, Area, RatingCode, Count, Year, Address)
2. Asymmetric Instruction-Conditioned Embeddings (Query-to-Answer matching with Gemma 2)
3. 2D Spatial Layout Geometry (Bounding Box edge proximity & Western reading flow)
4. ACRE Decision Arbiter (EXECUTE, CLARIFY, ESCALATE)
"""

import math
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple
import numpy as np

from research.track1_followup.playground import (
    VisualElement,
    Spatial2DScorer,
    GemmaEmbeddingEngine,
    ACREDecisionArbiter,
)


class UniversalPrimitiveType(str, Enum):
    CURRENCY = "currency"
    AREA = "area"
    RATING_CODE = "rating_code"
    COUNT = "count"
    YEAR = "year"
    ADDRESS = "address"
    FREE_TEXT = "free_text"


@dataclass
class TargetFieldContract:
    field_name: str
    primitive_type: UniversalPrimitiveType
    # Instruction-prompt for EmbeddingGemma dual-encoder Q&A mapping
    instruction_prompt: str
    # Semantic label clues (universal across sites)
    label_hints: List[str]
    description: str


# Universal Domain Schema Contracts (Site-Agnostic)
UNIVERSAL_REAL_ESTATE_SCHEMA: List[TargetFieldContract] = [
    TargetFieldContract(
        field_name="vraagprijs",
        primitive_type=UniversalPrimitiveType.CURRENCY,
        instruction_prompt="Vind het exacte te betalen geldbedrag, de koopprijs of de maandelijkse huurprijs",
        label_hints=["vraagprijs", "prijs", "huurprijs", "koopprijs", "price", "tarief", "kosten", "bedrag"],
        description="Monetair bedrag van de woningtransactie"
    ),
    TargetFieldContract(
        field_name="woonoppervlakte",
        primitive_type=UniversalPrimitiveType.AREA,
        instruction_prompt="Vind het aantal vierkante meters woonoppervlakte of leefruimte van het pand",
        label_hints=["woonoppervlakte", "woonoppervlak", "oppervlakte", "living area", "surface", "formaat"],
        description="Grootte in vierkante meters (m²)"
    ),
    TargetFieldContract(
        field_name="energielabel",
        primitive_type=UniversalPrimitiveType.RATING_CODE,
        instruction_prompt="Vind de officiële energielabel-letter (A++++ tot en met G) van het energiecertificaat",
        label_hints=["energielabel", "energie", "energy label", "epc"],
        description="Energielabel classificatie (A t/m G)"
    ),
    TargetFieldContract(
        field_name="kamers",
        primitive_type=UniversalPrimitiveType.COUNT,
        instruction_prompt="Vind het aantal kamers of slaapkamers in de woning",
        label_hints=["kamers", "aantal kamers", "slaapkamers", "rooms", "bedrooms", "pieces"],
        description="Aantal kamers of slaapkamers"
    ),
    TargetFieldContract(
        field_name="bouwjaar",
        primitive_type=UniversalPrimitiveType.YEAR,
        instruction_prompt="Vind het 4-cijferige constructiejaar of bouwjaar waarin het pand werd gebouwd",
        label_hints=["bouwjaar", "jaar", "year built", "built", "constructiejaar"],
        description="Historisch jaartal van constructie"
    ),
    TargetFieldContract(
        field_name="adres",
        primitive_type=UniversalPrimitiveType.ADDRESS,
        instruction_prompt="Vind het officiële straatadres inclusief huisnummer en eventuele postcode van het pand",
        label_hints=["adres", "locatie", "straat", "address", "location"],
        description="Locatieadres en straatnaam"
    ),
]


class UniversalTypeParser:
    """Site-agnostic parser for universal primitive data types (Currency, Area, Year, etc.)."""

    # International currency symbols, formats and codes
    RE_CURRENCY = re.compile(
        r"(€|eur|\$|£|¥)\s*[\d\.,]+|\b\d{1,3}(\.\d{3})+(,-|,\d{2})?\b|(\b\d+,-|\b\d+\s*euro\b)",
        re.IGNORECASE
    )
    RE_AREA = re.compile(
        r"\b\d+([\.,]\d+)?\s*(m²|m2|sqm|sq\s*ft|vierkante\s*meter)\b|\b\d+(m2|m²)\b",
        re.IGNORECASE
    )
    RE_RATING = re.compile(
        r"^(label\s*)?([A-G](\+{1,4})?)$|\benergielabel\s*([A-G](\+{1,4})?)\b",
        re.IGNORECASE
    )
    RE_COUNT = re.compile(
        r"\b\d+\s*(kamer|kamers|slaapkamer|slaapkamers|room|rooms|bed|k\.)\b",
        re.IGNORECASE
    )
    RE_YEAR = re.compile(
        r"\b(1[6-9]\d{2}|20[0-2]\d)\b"
    )
    RE_ADDRESS = re.compile(
        r"\b\d{4}\s*[A-Z]{2}\b|\b(straat|laan|weg|gracht|kade|singel|plein|dijk|pad|steeg)\s+\d+\b",
        re.IGNORECASE
    )

    @classmethod
    def evaluate_type_compatibility(cls, text: str, expected_type: UniversalPrimitiveType) -> float:
        """Returns 1.0 if candidate satisfies the universal primitive type, 0.0 otherwise."""
        text_clean = text.strip()
        if not text_clean:
            return 0.0

        if expected_type == UniversalPrimitiveType.CURRENCY:
            # Must contain price/currency signature and numbers
            return 1.0 if bool(cls.RE_CURRENCY.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.AREA:
            return 1.0 if bool(cls.RE_AREA.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.RATING_CODE:
            return 1.0 if bool(cls.RE_RATING.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.COUNT:
            return 1.0 if bool(cls.RE_COUNT.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.YEAR:
            # Must contain a valid historical 4-digit year
            return 1.0 if bool(cls.RE_YEAR.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.ADDRESS:
            return 1.0 if bool(cls.RE_ADDRESS.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.FREE_TEXT:
            return 1.0

        return 0.5


class NeuroSymbolicSchemaExtractor:
    """Fuses Universal Primitive Types + Asymmetric Q&A Embeddings + 2D Geometry + ACRE Arbiter."""

    def __init__(
        self,
        use_geometry: bool = True,
        use_embeddings: bool = True,
        execute_threshold: float = 0.60,
        ambiguity_margin: float = 0.08,
    ):
        self.use_geometry = use_geometry
        self.use_embeddings = use_embeddings
        self.spatial_scorer = Spatial2DScorer()
        self.embedding_engine = GemmaEmbeddingEngine(dimensions=256)
        self.arbiter = ACREDecisionArbiter(
            execute_threshold=execute_threshold,
            ambiguity_margin=ambiguity_margin,
        )

    def extract_document(
        self,
        visual_elements: Sequence[VisualElement],
        schema: Sequence[TargetFieldContract] = UNIVERSAL_REAL_ESTATE_SCHEMA,
    ) -> Dict[str, Any]:
        """Extracts all schema fields from a set of visual DOM elements."""
        extracted = {}

        # 1. Precompute candidate embeddings using passage role
        cand_texts = [el.text for el in visual_elements]
        cand_vectors = self.embedding_engine.embed(cand_texts, role="DOCUMENT")
        vec_map = {el.id: np.array(v, dtype=np.float32) for el, v in zip(visual_elements, cand_vectors)}

        for contract in schema:
            f_name = contract.field_name
            p_type = contract.primitive_type

            # Step 1: Primitive Type Gating (Zero-out invalid types)
            type_compat_map = {
                el.id: UniversalTypeParser.evaluate_type_compatibility(el.text, p_type)
                for el in visual_elements
            }
            valid_candidates = [el for el in visual_elements if type_compat_map[el.id] > 0.0]

            if not valid_candidates:
                # Type contract violation: no valid instance exists on this page
                extracted[f_name] = {
                    "found": False,
                    "value": "Niet aangetroffen op deze pagina",
                    "primitive_type": p_type.value,
                    "policy_action": "ESCALATE",
                    "confidence": 0.0,
                    "decision_margin": 0.0,
                    "explanation": f"Geen geldig element gevonden dat voldoet aan het primitieve type '{p_type.value}'.",
                }
                continue

            # Step 2: Asymmetric Q&A Query Vector (Query Role)
            query_text = contract.instruction_prompt
            query_vector = np.array(self.embedding_engine.embed([query_text], role="QUERY")[0], dtype=np.float32)

            # Step 3: Anchor Label Detection (if explicit label exists)
            anchor_candidates = []
            for el in visual_elements:
                t_lower = el.text.lower()
                if any(h in t_lower for h in contract.label_hints):
                    anchor_candidates.append(el)

            has_anchor = bool(anchor_candidates)
            best_anchor = anchor_candidates[0] if has_anchor else None

            # Step 4: Multi-Modal Scoring
            scores = {}
            score_breakdowns = {}

            for idx, c in enumerate(valid_candidates):
                # A. Asymmetric Q&A Semantic Affinity
                if self.use_embeddings:
                    qa_sim = self.embedding_engine.cosine_similarity(query_vector, vec_map[c.id])
                else:
                    qa_sim = 0.50

                # B. 2D Layout Geometry Score
                if self.use_geometry and best_anchor is not None:
                    spat_score, spat_details = self.spatial_scorer.score(best_anchor, c)
                elif self.use_geometry:
                    # In overview/grid pages without single anchor:
                    # Reading order priority (elements higher up or prominent)
                    y_factor = max(0.2, 1.0 - (c.y / 2800.0) * 0.4)
                    spat_score = y_factor
                    spat_details = {"card_priority": round(y_factor, 3)}
                else:
                    spat_score = 1.0 / (idx + 1.0)
                    spat_details = {"order_idx": idx}

                # C. Composite Fusion: 0.50 Q&A Semantics + 0.50 2D Geometry
                composite = 0.50 * qa_sim + 0.50 * spat_score
                scores[c.id] = composite
                score_breakdowns[c.id] = {
                    "text": c.text,
                    "bbox": c.bbox,
                    "qa_sim": round(qa_sim, 4),
                    "spat_score": round(spat_score, 4),
                    "composite": round(composite, 4),
                    "details": spat_details,
                }

            # Step 5: ACRE Decision Arbiter
            decision = self.arbiter.decide(scores, valid_candidates, target_field=f_name)

            extracted[f_name] = {
                "found": True,
                "value": decision["selected_text"],
                "element_id": decision["selected_id"],
                "primitive_type": p_type.value,
                "instruction_prompt": contract.instruction_prompt,
                "anchor": {"text": best_anchor.text, "bbox": best_anchor.bbox} if best_anchor else {"text": "Kaartlayout", "bbox": (0, 0, 0, 0)},
                "policy_action": decision["policy_action"],
                "confidence": decision["confidence"],
                "decision_margin": decision["decision_margin"],
                "explanation": decision["explanation"],
            }

        return extracted
