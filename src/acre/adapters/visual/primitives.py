"""ACRE Adapters: Visual - Universal Primitive Type Parser.

Provides site-agnostic syntactic and semantic type classification
for data entities across documents, forms, and web interfaces.
"""

from __future__ import annotations

import re
from typing import Optional, Tuple
from src.acre.adapters.visual.contracts import UniversalPrimitiveType


class UniversalTypeParser:
    """Classifies and standardizes visual text fragments into canonical primitive datatypes."""

    # Currencies: Symbols (€, $, £, ¥, CHF), ISO codes (EUR, USD), and localized words
    RE_CURRENCY = re.compile(
        r"(€|eur|\$|£|¥|chf)\s*[\d\.,]+|\b\d{1,3}(\.\d{3})+(,-|,\d{2})?\b|(\b\d+,-|\b\d+\s*(euro|dollar|pond|euro\'s)\b)",
        re.IGNORECASE,
    )

    # Physical Surface / Living Area
    RE_AREA = re.compile(
        r"\b\d+([\.,]\d+)?\s*(m²|m2|sqm|sq\s*ft|vierkante\s*meter|ha|hectare)\b|\b\d+(m2|m²)\b",
        re.IGNORECASE,
    )

    # Standard Rating Codes (Energy efficiency, Safety certifications: A++++ through G)
    RE_RATING = re.compile(
        r"^(label\s*)?([A-G](\+{1,4})?)$|\b(energielabel|energy\s*rating|label)\s*[:\-]?\s*([A-G](\+{1,4})?)\b",
        re.IGNORECASE,
    )

    # Count / Quantities (rooms, bedrooms, units, items)
    RE_COUNT = re.compile(
        r"\b\d+\s*(kamer|kamers|slaapkamer|slaapkamers|room|rooms|bed|k\.|units|stuks)\b",
        re.IGNORECASE,
    )

    # 4-Digit Historical and Construction Years (1600 - 2029)
    RE_YEAR = re.compile(
        r"\b(1[6-9]\d{2}|20[0-2]\d)\b"
    )

    # Address: Postcodes (NL 1234 AB, UK, etc.) and Street name indicators
    RE_ADDRESS = re.compile(
        r"\b\d{4}\s*[A-Z]{2}\b|\b[A-Za-z]*(straat|laan|weg|gracht|kade|singel|plein|dijk|pad|steeg|boulevard|dreef)\s+\d+\b|\b\d+\s+[A-Za-z\s]+(street|st|avenue|ave|road|rd|drive|lane|ln|way)\b",
        re.IGNORECASE,
    )

    # Date expressions (DD-MM-YYYY, YYYY-MM-DD, etc.)
    RE_DATE = re.compile(
        r"\b(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}|\d{4}[\/\-\.]\d{1,2}[\/\-\.]\d{1,2})\b",
        re.IGNORECASE,
    )

    # Percentages
    RE_PERCENTAGE = re.compile(
        r"\b\d+([\.,]\d+)?\s*%\b"
    )

    # Phone numbers
    RE_PHONE = re.compile(
        r"(\+?\d{1,3}[\s\-]?)?(\(?\d{2,4}\)?[\s\-]?)?\d{3,4}[\s\-]?\d{3,4}\b"
    )

    @classmethod
    def evaluate_type_compatibility(cls, text: str, expected_type: UniversalPrimitiveType) -> float:
        """Computes a compatibility score [0.0, 1.0] indicating whether the candidate text matches the expected type.
        Returns:
            1.0 for an unambiguous match
            0.0 if the type contract is violated
        """
        text_clean = text.strip()
        if not text_clean:
            return 0.0

        if expected_type == UniversalPrimitiveType.CURRENCY:
            return 1.0 if bool(cls.RE_CURRENCY.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.AREA:
            return 1.0 if bool(cls.RE_AREA.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.RATING_CODE:
            return 1.0 if bool(cls.RE_RATING.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.COUNT:
            return 1.0 if bool(cls.RE_COUNT.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.YEAR:
            return 1.0 if bool(cls.RE_YEAR.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.ADDRESS:
            return 1.0 if bool(cls.RE_ADDRESS.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.DATE:
            return 1.0 if bool(cls.RE_DATE.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.PERCENTAGE:
            return 1.0 if bool(cls.RE_PERCENTAGE.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.PHONE:
            return 1.0 if bool(cls.RE_PHONE.search(text_clean)) else 0.0

        elif expected_type == UniversalPrimitiveType.FREE_TEXT:
            return 1.0

        return 0.5

    @classmethod
    def clean_value(cls, text: str, expected_type: UniversalPrimitiveType) -> str:
        """Extracts and normalizes the core entity substring from surrounding text."""
        text_clean = text.strip()
        if not text_clean:
            return ""

        if expected_type == UniversalPrimitiveType.CURRENCY:
            match = cls.RE_CURRENCY.search(text_clean)
            if match:
                return match.group(0).strip()

        elif expected_type == UniversalPrimitiveType.AREA:
            match = cls.RE_AREA.search(text_clean)
            if match:
                return match.group(0).strip()

        elif expected_type == UniversalPrimitiveType.RATING_CODE:
            match = cls.RE_RATING.search(text_clean)
            if match:
                # Return the rating letter group
                for g in reversed(match.groups()):
                    if g and re.match(r"^[A-G](\+{1,4})?$", g, re.IGNORECASE):
                        return g.upper().strip()
                return match.group(0).strip()

        elif expected_type == UniversalPrimitiveType.COUNT:
            match = cls.RE_COUNT.search(text_clean)
            if match:
                return match.group(0).strip()

        elif expected_type == UniversalPrimitiveType.YEAR:
            match = cls.RE_YEAR.search(text_clean)
            if match:
                return match.group(0).strip()

        elif expected_type == UniversalPrimitiveType.PERCENTAGE:
            match = cls.RE_PERCENTAGE.search(text_clean)
            if match:
                return match.group(0).strip()

        return text_clean
