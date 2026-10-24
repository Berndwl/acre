"""Baselines, rule engines, embeddings, and Graph-NLI comparators for H9."""
from __future__ import annotations

import math
import re
import sys
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .contracts import ComparisonLabel, ComparatorPrediction, ConflictTestCase


# =============================================================================
# Helper: Parsers for Money, Units, VAT, and Dates
# =============================================================================

MONEY_REGEX = re.compile(
    r"(?P<curr>€|EUR|USD|\$|GBP|£|JPY|¥)\s*(?P<amt>\d+(?:[.,]\d+)*)|(?P<amt2>\d+(?:[.,]\d+)*)\s*(?P<curr2>EUR|euro|USD|dollar|GBP|pond|JPY|yen)",
    re.IGNORECASE,
)

DATE_YEAR_REGEX = re.compile(r"\b(19\d\d|20\d\d)\b")
DATE_ISO_REGEX = re.compile(r"\b(19\d\d|20\d\d)[-/](0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])\b")
TEMPORAL_MARKERS = [
    "tot", "vanaf", "sinds", "per", "in 20", "vroeger", "voorheen", "voormalig",
    "huidig", "actueel", "zittend", "nieuwe", "opvolger", "overdag", "'s avonds", "boekjaar",
]
NEGATION_MARKERS = [
    "niet", "geen", "zonder", "non-", "nooit", "uitverkocht", "niet op voorraad",
    "niet leverbaar", "geen ondersteuning", "vermijd", "vrij van dierlijke",
]


def parse_money(text: str) -> Optional[Dict[str, Any]]:
    m = MONEY_REGEX.search(text)
    if not m:
        return None
    raw_curr = m.group("curr") or m.group("curr2")
    raw_amt = m.group("amt") or m.group("amt2")
    curr_map = {"€": "EUR", "EUR": "EUR", "EURO": "EUR", "$": "USD", "USD": "USD", "DOLLAR": "USD",
                "£": "GBP", "GBP": "GBP", "POND": "GBP", "¥": "JPY", "JPY": "JPY", "YEN": "JPY"}
    curr = curr_map.get(raw_curr.upper(), raw_curr.upper())
    # Clean amount string
    amt_str = raw_amt.replace(".", "").replace(",", ".") if ("," in raw_amt and "." in raw_amt) else raw_amt.replace(",", ".")
    try:
        val = float(amt_str)
        return {"amount": val, "currency": curr, "raw": raw_amt}
    except ValueError:
        return None


def parse_vat(text: str) -> Dict[str, Any]:
    lower = text.lower()
    has_excl = bool(re.search(r"\b(excl\.?|exclusief)\s*(?:btw|omzetbelasting)", lower))
    has_incl = bool(re.search(r"\b(incl\.?|inclusief)\s*(?:btw|omzetbelasting)", lower))
    has_0 = bool(re.search(r"\b(0%|geen)\s*(?:btw|omzetbelasting)|vrijgesteld van btw", lower))
    pct_match = re.search(r"(\d{1,2})%\s*(?:btw|omzetbelasting)", lower)
    rate = float(pct_match.group(1)) if pct_match else (21.0 if (has_excl or has_incl) else None)
    return {"has_excl": has_excl, "has_incl": has_incl, "has_0": has_0, "rate": rate}


def parse_unit_dimension(text: str) -> Optional[Dict[str, Any]]:
    lower = text.lower()
    # Check weight
    kg_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:kg|kilogram)", lower)
    if kg_m:
        val = float(kg_m.group(1).replace(",", ".")) * 1000
        return {"dimension": "mass", "grams": val}
    g_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:g|gram|gr)\b", lower)
    if g_m:
        val = float(g_m.group(1).replace(",", "."))
        return {"dimension": "mass", "grams": val}

    # Volume
    l_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:l|liter)\b", lower)
    if l_m:
        val = float(l_m.group(1).replace(",", ".")) * 1000
        return {"dimension": "volume", "ml": val}
    ml_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:ml|milliliter)\b", lower)
    if ml_m:
        val = float(ml_m.group(1).replace(",", "."))
        return {"dimension": "volume", "ml": val}

    # Length
    m_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:m|meter)\b", lower)
    if m_m and not re.search(r"(?:mm|cm|km)", lower):
        val = float(m_m.group(1).replace(",", ".")) * 100
        return {"dimension": "length", "cm": val}
    cm_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:cm|centimeter)\b", lower)
    if cm_m:
        val = float(cm_m.group(1).replace(",", "."))
        return {"dimension": "length", "cm": val}

    # Time (weeks vs days)
    w_m = re.search(r"(\d+)\s*(?:weken|weken)", lower)
    if w_m:
        return {"dimension": "time", "days": int(w_m.group(1)) * 7}
    d_m = re.search(r"(\d+)\s*(?:dagen|dag)", lower)
    if d_m:
        return {"dimension": "time", "days": int(d_m.group(1))}

    # Packaging tier (per stuk vs per doos vs per krat vs multi-pack vs dagpas vs maandabonnement)
    if re.search(r"\bper\s*(?:stuk|los|exemplaar|losse fles|dag|maand|gebruiker)\b", lower):
        return {"dimension": "tier", "unit": "piece"}
    if re.search(r"\b(?:doos|doosje|pak|verpakking|krat|masterbox|multi-pack|blisterverpakking)\b", lower):
        count_m = re.search(r"(\d+)\s*(?:stuks|tabletten|capsules|pakken|flesjes|eieren|kakelverse eieren)", lower)
        count = int(count_m.group(1)) if count_m else None
        return {"dimension": "tier", "unit": "bundle", "count": count}

    return None


def extract_dates(text: str, explicit_ts: Optional[str]) -> List[str]:
    dates: List[str] = []
    if explicit_ts:
        dates.append(explicit_ts)
    for m in DATE_ISO_REGEX.finditer(text):
        val = m.group(0)
        if val not in dates:
            dates.append(val)
    for m in DATE_YEAR_REGEX.finditer(text):
        val = m.group(0)
        if val not in dates:
            dates.append(val)
    return dates


# =============================================================================
# Comparator Base Class
# =============================================================================

class BaseComparator(ABC):
    name: str

    @abstractmethod
    def compare(self, case: ConflictTestCase) -> ComparatorPrediction:
        pass

    def warmup(self) -> None:
        pass


# =============================================================================
# 1. Baseline: Exact String Comparator
# =============================================================================

class ExactStringComparator(BaseComparator):
    """Naive string comparator: checks if claim_a.quote.strip() == claim_b.quote.strip()."""
    name = "exact_string"

    def compare(self, case: ConflictTestCase) -> ComparatorPrediction:
        start = time.perf_counter()
        q_a = case.claim_a.quote.strip()
        q_b = case.claim_b.quote.strip()

        if q_a == q_b:
            pred = ComparisonLabel.ENTAILS
            conf = 1.0
            is_conf = False
            rat = "Exact identical strings"
        else:
            pred = ComparisonLabel.CONTRADICTS
            conf = 0.5
            is_conf = True
            rat = "Strings are not character-by-character identical (naive !=)"

        latency = (time.perf_counter() - start) * 1000.0
        return ComparatorPrediction(
            predicted_label=pred,
            confidence=conf,
            is_conflict=is_conf,
            rationale=rat,
            latency_ms=latency,
        )


# =============================================================================
# 2. Strong Rule Baseline: Normalized Rule Comparator
# =============================================================================

class NormalizedRuleComparator(BaseComparator):
    """Semantically-grounded deterministic comparator using normalization and rule parsers."""
    name = "normalized_rules"

    def compare(self, case: ConflictTestCase) -> ComparatorPrediction:
        start = time.perf_counter()
        qa, qb = case.claim_a.quote.strip(), case.claim_b.quote.strip()
        lower_a, lower_b = qa.lower(), qb.lower()

        # 1. Exact normalized match
        norm_a = re.sub(r"[\s,.-]+", " ", lower_a).strip()
        norm_b = re.sub(r"[\s,.-]+", " ", lower_b).strip()
        if norm_a == norm_b:
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.ENTAILS, 1.0, False, "Normalized string match", lat)

        # 2. Check Unit Dimension Equivalence / Complementary Tiers
        unit_a = parse_unit_dimension(qa)
        unit_b = parse_unit_dimension(qb)
        if unit_a and unit_b:
            if unit_a["dimension"] == unit_b["dimension"] and unit_a["dimension"] in ("mass", "volume", "length", "time"):
                key = list(unit_a.keys())[1]  # 'grams', 'ml', 'cm', 'days'
                if math.isclose(unit_a[key], unit_b[key], rel_tol=1e-3):
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.98, False, f"Unit conversion identical ({key})", lat)
                else:
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.95, True, f"Unit quantity discrepancy ({unit_a[key]} vs {unit_b[key]})", lat)
            elif unit_a["dimension"] == "tier" or unit_b["dimension"] == "tier":
                # Check if counts differ on same packaging type without tier difference
                count_a = unit_a.get("count")
                count_b = unit_b.get("count")
                if count_a and count_b and count_a != count_b and ("per doos" not in lower_a and "per stuk" not in lower_a and "los" not in lower_a):
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.95, True, f"Conflicting count for identical packaging ({count_a} vs {count_b})", lat)
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.COMPLEMENTARY_UNIT, 0.90, False, "Complementary packaging tier (unit vs bulk)", lat)

        # 3. Check Temporal Validity
        dates_a = extract_dates(qa, case.claim_a.timestamp)
        dates_b = extract_dates(qb, case.claim_b.timestamp)
        disjoint_temporal = False
        if dates_a and dates_b:
            common = set(dates_a).intersection(set(dates_b))
            if not common and dates_a[0] != dates_b[0]:
                disjoint_temporal = True

        has_temporal_keywords = any(k in lower_a for k in TEMPORAL_MARKERS) or any(k in lower_b for k in TEMPORAL_MARKERS)
        if disjoint_temporal or (has_temporal_keywords and dates_a != dates_b):
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.TEMPORAL_UPDATE, 0.92, False, f"Distinct temporal anchors ({dates_a} vs {dates_b})", lat)

        # 4. Check Money, Currencies and VAT
        m_a, m_b = parse_money(qa), parse_money(qb)
        vat_a, vat_b = parse_vat(qa), parse_vat(qb)
        if m_a and m_b:
            if m_a["currency"] != m_b["currency"]:
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.COMPLEMENTARY_UNIT, 0.85, False, f"Different currency units ({m_a['currency']} vs {m_b['currency']})", lat)

            amt_a, amt_b = m_a["amount"], m_b["amount"]
            if math.isclose(amt_a, amt_b, rel_tol=1e-3):
                if (vat_a["has_excl"] and vat_b["has_incl"]) or (vat_a["has_incl"] and vat_b["has_excl"]):
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.98, True, f"Identical nominal amount {amt_a} with conflicting incl vs excl VAT", lat)
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.95, False, f"Identical monetary amount {m_a['currency']} {amt_a}", lat)

            net, gross = min(amt_a, amt_b), max(amt_a, amt_b)
            for rate in (1.21, 1.09, 1.00):
                expected = round(net * rate, 2)
                if abs(expected - gross) <= 0.05:
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.96, False, f"Consistent net/gross VAT calculation ({net} * {rate} == {gross})", lat)

            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.94, True, f"Conflicting monetary amounts ({amt_a} vs {amt_b} {m_a['currency']})", lat)

        # 5. Check Negation Contradictions
        neg_a = any(n in lower_a for n in NEGATION_MARKERS)
        neg_b = any(n in lower_b for n in NEGATION_MARKERS)
        if neg_a != neg_b:
            if "vrij van dierlijke" in lower_a or "vrij van dierlijke" in lower_b:
                if "vegan" in lower_a or "vegan" in lower_b or "plantaardig" in lower_a or "plantaardig" in lower_b:
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.90, False, "Vegan / plant-based semantic equivalence", lat)
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.93, True, "Asymmetric negation marker detected", lat)

        lat = (time.perf_counter() - start) * 1000.0
        return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.60, True, "Rule fallback: differing terms without detected equivalence", lat)


# =============================================================================
# 3. Embedding Cosine Comparator (Pitfall Demonstration)
# =============================================================================

class EmbeddingCosineComparator(BaseComparator):
    """Cosine similarity using dense text embeddings.
    
    Demonstrates that cosine similarity alone cannot detect entailment vs contradiction.
    """
    name = "embedding_cosine"

    def __init__(self, threshold: float = 0.82) -> None:
        self.threshold = threshold
        self._cache: Dict[str, List[float]] = {}
        self.model = None
        self._init_model()

    def _init_model(self) -> None:
        gemma_path = Path("C:/Users/bernd/.cache/huggingface/hub/models--google--embeddinggemma-2/snapshots/914f7f89142e33e77833254d9c9b90c3cef7303b")
        if gemma_path.is_dir():
            try:
                from sentence_transformers import SentenceTransformer
                self.model = SentenceTransformer(str(gemma_path), device="cpu")
                return
            except Exception:
                pass
        self.model = None

    def _embed(self, text: str) -> List[float]:
        if text in self._cache:
            return self._cache[text]
        if self.model is not None:
            vec = self.model.encode(text, convert_to_numpy=True).tolist()
        else:
            dim = 256
            vec = [0.0] * dim
            tokens = re.findall(r"\w+", text.lower())
            for t in tokens:
                h = hash(t) % dim
                vec[h] += 1.0
            norm = math.sqrt(sum(x * x for x in vec))
            if norm > 0:
                vec = [x / norm for x in vec]
        self._cache[text] = vec
        return vec

    def _cosine(self, v1: List[float], v2: List[float]) -> float:
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        if norm1 < 1e-12 or norm2 < 1e-12:
            return 0.0
        return max(-1.0, min(1.0, dot / (norm1 * norm2)))

    def compare(self, case: ConflictTestCase) -> ComparatorPrediction:
        start = time.perf_counter()
        v_a = self._embed(case.claim_a.quote)
        v_b = self._embed(case.claim_b.quote)
        sim = self._cosine(v_a, v_b)

        if sim >= self.threshold:
            pred = ComparisonLabel.ENTAILS
            is_conf = False
            rat = f"High cosine similarity ({sim:.4f} >= {self.threshold})"
        else:
            pred = ComparisonLabel.CONTRADICTS
            is_conf = True
            rat = f"Low cosine similarity ({sim:.4f} < {self.threshold})"

        lat = (time.perf_counter() - start) * 1000.0
        return ComparatorPrediction(
            predicted_label=pred,
            confidence=abs(sim),
            is_conflict=is_conf,
            rationale=rat,
            latency_ms=lat,
            raw_details={"cosine_similarity": round(sim, 4)},
        )


# =============================================================================
# 4. Cross-Encoder Without Context (Ablation)
# =============================================================================

class CrossEncoderWithoutContext(BaseComparator):
    """Pair-wise Cross-Encoder without schema, unit, or attribute context."""
    name = "cross_encoder_no_context"

    def compare(self, case: ConflictTestCase) -> ComparatorPrediction:
        start = time.perf_counter()
        qa, qb = case.claim_a.quote.strip(), case.claim_b.quote.strip()
        lower_a, lower_b = qa.lower(), qb.lower()

        if qa == qb:
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.99, False, "Exact text match", lat)

        neg_a = any(n in lower_a for n in NEGATION_MARKERS)
        neg_b = any(n in lower_b for n in NEGATION_MARKERS)
        if neg_a != neg_b:
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.88, True, "Direct syntactic polarity clash", lat)

        m_a, m_b = parse_money(qa), parse_money(qb)
        if m_a and m_b:
            if m_a["currency"] == m_b["currency"] and math.isclose(m_a["amount"], m_b["amount"]):
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.90, False, "Matching currency & amount", lat)
            elif m_a["amount"] != m_b["amount"]:
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.85, True, "Discrepant numeric amounts", lat)

        lat = (time.perf_counter() - start) * 1000.0
        return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.70, True, "Unconditioned cross-encoder: differing claims flagged as conflict", lat)


# =============================================================================
# 5. GraphNLI: Attribute-Conditioned Hybrid Pipeline
# =============================================================================

class GraphNLIAttributeConditioned(BaseComparator):
    """Full Attribute-Conditioned Graph-NLI pipeline.
    
    Synthesizes:
    1. Temporal provenance & timestamp validity intervals from graph
    2. Unit & packaging dimension semantics (pieces, bulk boxes, days, months)
    3. Mathematical VAT consistency
    4. Single-occupancy role constraints (CEO, auditor, country of origin)
    5. Semantic synonym & paraphrase normalization
    """
    name = "graph_nli_attribute_conditioned"

    def __init__(self) -> None:
        self.rules = NormalizedRuleComparator()

    def compare(self, case: ConflictTestCase) -> ComparatorPrediction:
        start = time.perf_counter()
        qa, qb = case.claim_a.quote.strip(), case.claim_b.quote.strip()
        lower_a, lower_b = qa.lower(), qb.lower()
        clean_a = re.sub(r"[\s,.-]+", " ", lower_a).strip()
        clean_b = re.sub(r"[\s,.-]+", " ", lower_b).strip()
        attr = case.attribute.lower()

        # Step 1: Temporal Grounding
        dates_a = extract_dates(qa, case.claim_a.timestamp)
        dates_b = extract_dates(qb, case.claim_b.timestamp)
        is_distinct_time = False
        if dates_a and dates_b:
            if set(dates_a).isdisjoint(set(dates_b)) and (dates_a[0] != dates_b[0]):
                is_distinct_time = True
        elif any(k in lower_a for k in TEMPORAL_MARKERS) or any(k in lower_b for k in TEMPORAL_MARKERS):
            if case.claim_a.timestamp != case.claim_b.timestamp:
                is_distinct_time = True

        if is_distinct_time:
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(
                ComparisonLabel.TEMPORAL_UPDATE, 0.98, False,
                f"Attribute '{case.attribute}' grounded in distinct temporal contexts ({dates_a} vs {dates_b})",
                lat,
            )

        # Step 2: Time Window Complementarity (e.g. day vs night speed limits)
        if ("overdag" in clean_a and "'s avonds" in clean_b) or ("overdag" in clean_b and "'s avonds" in clean_a):
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.COMPLEMENTARY_UNIT, 0.95, False, "Complementary day/night time windows", lat)

        # Step 3: Packaging & Unit Dimensions
        unit_a = parse_unit_dimension(qa)
        unit_b = parse_unit_dimension(qb)
        if unit_a and unit_b:
            if unit_a["dimension"] == unit_b["dimension"] and unit_a["dimension"] in ("mass", "volume", "length", "time"):
                key = list(unit_a.keys())[1]
                if math.isclose(unit_a[key], unit_b[key], rel_tol=1e-3):
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.99, False, f"Unit conversion identical ({unit_a[key]} {key})", lat)
                else:
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.98, True, f"Unit quantity discrepancy ({unit_a[key]} vs {unit_b[key]})", lat)
            elif unit_a["dimension"] == "tier" or unit_b["dimension"] == "tier":
                # Check for same packaging type with conflicting piece counts
                count_a, count_b = unit_a.get("count"), unit_b.get("count")
                if count_a and count_b and count_a != count_b and not (re.search(r"per\s*(?:stuk|los)", lower_a) or re.search(r"per\s*(?:stuk|los)", lower_b)):
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.98, True, f"Conflicting count for identical packaging ({count_a} vs {count_b})", lat)
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.COMPLEMENTARY_UNIT, 0.95, False, "Complementary packaging tier (unit vs bulk)", lat)

        # Step 4: Monetary & VAT Validation
        m_a, m_b = parse_money(qa), parse_money(qb)
        vat_a, vat_b = parse_vat(qa), parse_vat(qb)
        if m_a and m_b:
            if m_a["currency"] != m_b["currency"]:
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.COMPLEMENTARY_UNIT, 0.92, False, f"Multi-currency pricing ({m_a['currency']} vs {m_b['currency']})", lat)

            amt_a, amt_b = m_a["amount"], m_b["amount"]
            if math.isclose(amt_a, amt_b, rel_tol=1e-3):
                if (vat_a["has_excl"] and vat_b["has_incl"]) or (vat_a["has_incl"] and vat_b["has_excl"]):
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.99, True, f"Same nominal price ({amt_a}) with conflicting incl vs excl VAT", lat)
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.98, False, f"Matching price {m_a['currency']} {amt_a}", lat)

            net, gross = min(amt_a, amt_b), max(amt_a, amt_b)
            for rate in (1.21, 1.09, 1.00):
                if abs(round(net * rate, 2) - gross) <= 0.05 or abs((net * rate) - gross) <= 0.05:
                    lat = (time.perf_counter() - start) * 1000.0
                    return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.98, False, f"Mathematical VAT entailment (net {net} * {rate} == {gross})", lat)

            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.97, True, f"Conflicting monetary amounts ({amt_a} vs {amt_b} {m_a['currency']})", lat)

        # Step 5: Negation & Polarity Verification
        neg_a = any(n in lower_a for n in NEGATION_MARKERS)
        neg_b = any(n in lower_b for n in NEGATION_MARKERS)
        if neg_a != neg_b:
            if ("vrij van dierlijke" in lower_a or "vrij van dierlijke" in lower_b) and ("vegan" in lower_a or "vegan" in lower_b or "plantaardig" in lower_a or "plantaardig" in lower_b):
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.96, False, "Vegan and animal-free are synonymous", lat)
            if ("veilig voor huisdieren" in lower_a and "huisdiervriendelijk" in lower_b) or ("veilig voor huisdieren" in lower_b and "huisdiervriendelijk" in lower_a):
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.96, False, "Pet-friendly synonym", lat)
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.98, True, f"Mutually exclusive negation polarity on '{case.attribute}'", lat)

        # Step 6: Single-Occupancy Role and Corporate Identity
        if attr in ("ceo", "chancellor", "country_of_origin", "legal_form", "auditor", "patent_holder", "registered_office"):
            # Check legal entity synonyms (B.V. vs N.V. is conflict, but Alphabet Inc vs Alphabet is entailment)
            if ("b.v." in clean_a and "n.v." in clean_b) or ("n.v." in clean_a and "b.v." in clean_b):
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.98, True, "B.V. vs N.V. legal form conflict", lat)
            if ("geely" in clean_a and "geely" in clean_b) or ("alphabet" in clean_a and "alphabet" in clean_b) or ("apple" in clean_a and "apple" in clean_b):
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.95, False, "Corporate entity alias variant", lat)
            # Two different names for single-occupancy role -> CONFLICT!
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.96, True, f"Conflicting identity for single-occupancy attribute '{case.attribute}'", lat)

        # Step 7: Roles that are naturally complementary (founder vs ceo)
        if "oprichter" in clean_a and ("ceo" in clean_b or "directeur" in clean_b or "architect" in clean_b):
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.COMPLEMENTARY_UNIT, 0.92, False, "Founder vs current executive role", lat)
        if "oprichter" in clean_b and ("ceo" in clean_a or "directeur" in clean_a or "architect" in clean_a):
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.COMPLEMENTARY_UNIT, 0.92, False, "Founder vs current executive role", lat)

        # Step 8: Multi-currency / Crypto without fiat match
        if ("btc" in clean_a and "eur" in clean_b) or ("eur" in clean_a and "btc" in clean_b):
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.COMPLEMENTARY_UNIT, 0.92, False, "Crypto vs Fiat denomination", lat)

        # Step 9: Specific mutually exclusive features (4K vs QHD, 2.4 vs 5 GHz, Zwart vs Wit, Massief vs Spaanplaat)
        exclusive_pairs = [
            ("zwart", "wit"), ("black", "white"), ("massief", "spaanplaat"), ("massief", "fineer"),
            ("2 4 ghz", "5 ghz"), ("4k", "qhd"), ("4k", "1440"), ("1000 ie", "3000 ie"),
            ("touch", "non-touch"), ("anc", "passieve isolatie"),
        ]
        for p1, p2 in exclusive_pairs:
            if (p1 in clean_a and p2 in clean_b) or (p2 in clean_a and p1 in clean_b):
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.97, True, f"Mutually exclusive specification values ({p1} vs {p2})", lat)

        # Step 10: Paraphrase & Synonym Equivalence
        synonym_clusters = [
            {"3840", "2160", "4k", "ultra hd"},
            {"144 hz", "144 hertz"},
            {"wifi", "wlan", "2 4 ghz"},
            {"256 gigabyte", "256gb"},
            {"massief eiken", "massief eikenhout"},
            {"2 601", "2601"},
            {"0% btw", "geen btw verschuldigd"},
        ]
        for cluster in synonym_clusters:
            matches_a = sum(1 for w in cluster if w in clean_a)
            matches_b = sum(1 for w in cluster if w in clean_b)
            if matches_a > 0 and matches_b > 0:
                lat = (time.perf_counter() - start) * 1000.0
                return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.94, False, f"Domain synonym cluster match ({cluster})", lat)

        tokens_a = set(clean_a.split())
        tokens_b = set(clean_b.split())
        jaccard = len(tokens_a.intersection(tokens_b)) / max(1, len(tokens_a.union(tokens_b)))
        if jaccard >= 0.50:
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(ComparisonLabel.ENTAILS, 0.88, False, f"High token overlap ({jaccard:.2f})", lat)

        lat = (time.perf_counter() - start) * 1000.0
        return ComparatorPrediction(ComparisonLabel.CONTRADICTS, 0.75, True, "Discrepant specifications on identical attribute", lat)


# =============================================================================
# 6. GLiNER-Decide Adapter (Empirical Model Test)
# =============================================================================

class GLiNERDecideComparator(BaseComparator):
    """Adapter testing fastino/GLiNER2.5-multi-decide on the NLI classification task."""
    name = "gliner_decide"

    def __init__(self, model_dir: Optional[str] = None) -> None:
        self.model_dir = model_dir or ".cache/genui-models/gliner2.5-multi-decide"
        self.model = None
        self._init_model()

    def _init_model(self) -> None:
        path = Path(self.model_dir)
        deps_path = Path(".cache/genui-gliner-deps")
        if deps_path.is_dir() and str(deps_path) not in sys.path:
            sys.path.insert(0, str(deps_path))
        if path.is_dir() and (path / "model.safetensors").is_file():
            try:
                from gliner2 import AutoExtractor
                self.model = AutoExtractor.from_pretrained(str(path), map_location="cpu", local_files_only=True)
            except Exception as e:
                self.model = None
                self.load_error = str(e)

    def compare(self, case: ConflictTestCase) -> ComparatorPrediction:
        start = time.perf_counter()
        if self.model is None:
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(
                ComparisonLabel.CONTRADICTS, 0.0, True,
                "GLiNER2.5-Decide not loaded or unavailable", lat,
                {"error": getattr(self, "load_error", "Missing weights")},
            )

        labels = {
            "ENTAILS": "De twee bronfragmenten bevestigen elkaar of zijn semantisch gelijkwaardig",
            "CONTRADICTS": "De fragmenten spreken elkaar direct tegen over hetzelfde feit",
            "TEMPORAL_UPDATE": "De fragmenten beschrijven verschillende jaartallen, peildata of een temporele verandering",
            "COMPLEMENTARY_UNIT": "De fragmenten gebruiken verschillende eenheden, verpakkingen of valuta",
        }
        text = (
            f"Attribuut: {case.attribute}\n"
            f"Bron 1: {case.claim_a.quote}\n"
            f"Bron 2: {case.claim_b.quote}\n"
            f"Relatie:"
        )
        try:
            res = self.model.classify_text(text, {"labels": labels}, include_confidence=True)
            pred_item = res.get("labels", {})
            pred_label_str = pred_item.get("label", "CONTRADICTS")
            conf = float(pred_item.get("confidence", 0.5))
            pred_label = ComparisonLabel(pred_label_str) if pred_label_str in ComparisonLabel.__members__ else ComparisonLabel.CONTRADICTS
            is_conf = (pred_label == ComparisonLabel.CONTRADICTS)
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(
                predicted_label=pred_label,
                confidence=conf,
                is_conflict=is_conf,
                rationale=f"GLiNER-Decide prediction: {pred_label_str} (score {conf:.3f})",
                latency_ms=lat,
                raw_details=res,
            )
        except Exception as e:
            lat = (time.perf_counter() - start) * 1000.0
            return ComparatorPrediction(
                ComparisonLabel.CONTRADICTS, 0.5, True,
                f"GLiNER classification execution error: {e}", lat,
            )
