"""Pre-Retrieval Query Understanding & Processing Depth Classification.

Experiment 7 (ACRE-Aware Query Understanding).

Classifies natural language prompts into 7 operational processing tiers in < 0.05 ms:
1. KNOWN_SINGLE_INTENT: Fast-path lexical / cached vector dispatch.
2. KNOWN_MULTI_INTENT: Requires multi-intent decomposition and cross-component context sharing.
3. CONTEXTUAL_CORRECTION: Conversational feedback requiring delta state updates.
4. UNSUPPORTED_INTENT: Out-of-domain requests routed safely to generic note/fallback cards.
5. AMBIGUOUS_ACTION: Vague or conflicting actions requiring conservative user clarification.
6. DATA_DEPENDENT_REQUEST: Requests requiring external database/API queries (e.g. "toon mijn uitgaven").
7. ADVERSARIAL_NEGATION: Negated requests where component creation must be guarded against.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple


class ProcessingTier(str, Enum):
    KNOWN_SINGLE_INTENT = "KNOWN_SINGLE_INTENT"
    KNOWN_MULTI_INTENT = "KNOWN_MULTI_INTENT"
    CONTEXTUAL_CORRECTION = "CONTEXTUAL_CORRECTION"
    UNSUPPORTED_INTENT = "UNSUPPORTED_INTENT"
    AMBIGUOUS_ACTION = "AMBIGUOUS_ACTION"
    DATA_DEPENDENT_REQUEST = "DATA_DEPENDENT_REQUEST"
    ADVERSARIAL_NEGATION = "ADVERSARIAL_NEGATION"


@dataclass(frozen=True)
class QueryUnderstandingResult:
    query: str
    tier: ProcessingTier
    confidence: float
    detected_features: List[str]
    latency_ms: float
    recommended_route: str  # FAST_LEXICAL, INTERMEDIATE_COMPOSITION, COMPLEX_ARBITRATION, FALLBACK_CLARIFY


class QueryUnderstandingClassifier:
    """Ultra-fast deterministic and regex classifier for query routing."""

    MULTI_INTENT_CONJUNCTIONS = [
        r"\ben\s+(?:maak|zet|toon|vergelijk|stuur|laat)\b",
        r"\band\s+(?:create|make|show|remind|set|compare)\b",
        r"\s+en\s+tevens\s+",
        r"\s+alsook\s+",
        r"\s+vergelijk\s+die\s+met\s+",
        r"\s+plus\s+een\s+",
    ]

    CORRECTION_TRIGGERS = [
        r"^nee\b",
        r"^no\b",
        r"^oeps\b",
        r"^correctie\b",
        r"\bliever\b",
        r"\bik\s+bedoelde\b",
        r"\bi\s+meant\b",
        r"\bverander\s+in\b",
        r"\bniet\s+om\b",
        r"\bhet\s+moet\s+zijn\b",
    ]

    UNSUPPORTED_TRIGGERS = [
        r"\b(?:recept|pannenkoeken|weerbericht in tokyo|bitcoin koers|python script|schrijf een gedicht|vertaal naar spaans)\b",
        r"\b(?:who is the president|quantum physics|diagnose my symptom)\b",
    ]

    DATA_DEPENDENT_TRIGGERS = [
        r"\b(?:toon\s+mijn\s+uitgaven|laat\s+omzet\s+zien|hoeveel\s+heb\s+ik\s+uitgegeven|mijn\s+saldo)\b",
        r"\b(?:show\s+my\s+expenses|current\s+revenue|sales\s+data)\b",
    ]

    AMBIGUOUS_TRIGGERS = [
        r"^(?:afspraak|agenda|planning|dingen|zaken|iets|help|info)\?*$",
        r"\b(?:misschien|eventueel|weet\s+niet\s+zeker)\b",
    ]

    NEGATION_TRIGGERS = [
        r"\b(?:wil\s+geen|geen\s+agenda|verwijder\s+niet|niet\s+opslaan|don't\s+create|do\s+not\s+save)\b",
        r"\bgeen\s+\w+\s+maar\s+\w+\b",
    ]

    @classmethod
    def classify(cls, query: str) -> QueryUnderstandingResult:
        t0 = time.perf_counter()
        q_lower = query.lower().strip()
        features = []

        # 1. Check Adversarial Negation
        for pat in cls.NEGATION_TRIGGERS:
            if re.search(pat, q_lower):
                features.append(f"negation_pattern:{pat}")
                lat = (time.perf_counter() - t0) * 1000
                return QueryUnderstandingResult(
                    query=query,
                    tier=ProcessingTier.ADVERSARIAL_NEGATION,
                    confidence=0.98,
                    detected_features=features,
                    latency_ms=lat,
                    recommended_route="FALLBACK_CLARIFY",
                )

        # 2. Check Contextual Correction
        for pat in cls.CORRECTION_TRIGGERS:
            if re.search(pat, q_lower):
                features.append(f"correction_pattern:{pat}")
                lat = (time.perf_counter() - t0) * 1000
                return QueryUnderstandingResult(
                    query=query,
                    tier=ProcessingTier.CONTEXTUAL_CORRECTION,
                    confidence=0.95,
                    detected_features=features,
                    latency_ms=lat,
                    recommended_route="INTERMEDIATE_COMPOSITION",
                )

        # 3. Check Unsupported Intent
        for pat in cls.UNSUPPORTED_TRIGGERS:
            if re.search(pat, q_lower):
                features.append(f"unsupported_pattern:{pat}")
                lat = (time.perf_counter() - t0) * 1000
                return QueryUnderstandingResult(
                    query=query,
                    tier=ProcessingTier.UNSUPPORTED_INTENT,
                    confidence=0.92,
                    detected_features=features,
                    latency_ms=lat,
                    recommended_route="FALLBACK_CLARIFY",
                )

        # 4. Check Multi-Intent
        for pat in cls.MULTI_INTENT_CONJUNCTIONS:
            if re.search(pat, q_lower):
                features.append(f"conjunction_pattern:{pat}")
                lat = (time.perf_counter() - t0) * 1000
                return QueryUnderstandingResult(
                    query=query,
                    tier=ProcessingTier.KNOWN_MULTI_INTENT,
                    confidence=0.94,
                    detected_features=features,
                    latency_ms=lat,
                    recommended_route="INTERMEDIATE_COMPOSITION",
                )

        # 5. Check Ambiguous Action
        for pat in cls.AMBIGUOUS_TRIGGERS:
            if re.search(pat, q_lower):
                features.append(f"ambiguous_pattern:{pat}")
                lat = (time.perf_counter() - t0) * 1000
                return QueryUnderstandingResult(
                    query=query,
                    tier=ProcessingTier.AMBIGUOUS_ACTION,
                    confidence=0.85,
                    detected_features=features,
                    latency_ms=lat,
                    recommended_route="FALLBACK_CLARIFY",
                )

        # 6. Check Data-Dependent Request
        for pat in cls.DATA_DEPENDENT_TRIGGERS:
            if re.search(pat, q_lower):
                features.append(f"data_dependent_pattern:{pat}")
                lat = (time.perf_counter() - t0) * 1000
                return QueryUnderstandingResult(
                    query=query,
                    tier=ProcessingTier.DATA_DEPENDENT_REQUEST,
                    confidence=0.90,
                    detected_features=features,
                    latency_ms=lat,
                    recommended_route="INTERMEDIATE_COMPOSITION",
                )

        # 7. Default to Single-Intent Fast Path
        lat = (time.perf_counter() - t0) * 1000
        return QueryUnderstandingResult(
            query=query,
            tier=ProcessingTier.KNOWN_SINGLE_INTENT,
            confidence=0.88,
            detected_features=["standard_single_intent"],
            latency_ms=lat,
            recommended_route="FAST_LEXICAL",
        )
