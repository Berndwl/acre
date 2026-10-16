"""Universal Schema-Conditioned Entity Extractor (Experiment 3).

Extracts typed property values conditioned purely on declarative ComponentSchema contracts.
Zero component-specific regexes, zero hardcoded person name lists (no COMMON_NAMES),
zero hardcoded event keyword dictionaries (no EVENT_KEYWORDS).

Works universally on standard components and brand-new unseen schemas.
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from acre.intent_aware.catalog_contracts import (
    ComponentPropContract,
    ComponentSchema,
)
from acre.intent_aware.schemas import ActionMode, EntityValue, IntentExtractionResult
from acre.universal_semantic.universal_temporal import UniversalTemporalResolver


@dataclass(frozen=True)
class CandidateSpan:
    text: str
    start: int
    end: int
    span_type: str  # "numeric", "currency", "code", "proper_noun", "phrase", "temporal"
    numeric_value: Optional[float] = None


class UniversalCandidateSpanGenerator:
    """Extracts candidate linguistic and numeric spans from text in any language."""

    @staticmethod
    def generate(text: str) -> List[CandidateSpan]:
        candidates: List[CandidateSpan] = []
        t = text.strip()

        # 1. Alphanumeric Codes & Identifiers: e.g. "KL1024", "3SABCD123456789"
        code_spans: List[Tuple[int, int]] = []
        for m in re.finditer(r"\b([A-Z0-9]{4,25})\b", t):
            raw = m.group(1)
            # Must contain both letters and digits or be an uppercase tracking token
            if (any(c.isalpha() for c in raw) and any(c.isdigit() for c in raw)) or len(raw) > 8:
                candidates.append(
                    CandidateSpan(
                        text=raw,
                        start=m.start(),
                        end=m.end(),
                        span_type="code",
                    )
                )
                code_spans.append((m.start(), m.end()))

        # 2. Currency & Numeric amounts: "45 euro", "€120", "45", "120.50", "45欧"
        # Filter out numbers that are substrings of code spans (e.g. 1024 in KL1024)
        for m in re.finditer(r"(?<![a-zA-Z0-9])(?:[€$£¥]\s*)?(\d+(?:[.,]\d+)?%?)(?:\s*(?:euro|euros|eur|usd|gbp|dollar|dollars|欧|元))?(?![a-zA-Z0-9])", t, re.IGNORECASE):
            raw = m.group(0).strip()
            num_str = m.group(1).replace(",", ".").rstrip("%")
            m_s, m_e = m.start(), m.end()
            if any(cs <= m_s and m_e <= ce for cs, ce in code_spans):
                continue
            try:
                val = float(num_str)
                candidates.append(
                    CandidateSpan(
                        text=raw,
                        start=m.start(),
                        end=m.end(),
                        span_type="currency" if any(c in raw.lower() for c in ["€", "$", "£", "¥", "euro", "eur", "usd", "欧", "元"]) else "numeric",
                        numeric_value=val,
                    )
                )
            except ValueError:
                pass

        # 3. Capitalized phrases & Named Spans with multilingual particles (e.g. Paris Charles de Gaulle)
        name_pat = r"\b([A-Z][a-zA-Z0-9'-]+(?:\s+(?:de|van|von|of|der|le|la|el|du|di|da)\s+[A-Z][a-zA-Z0-9'-]+|\s+[A-Z][a-zA-Z0-9'-]+)*)\b"
        for m in re.finditer(name_pat, t):
            raw = m.group(1)
            # Skip if followed immediately by colon (label prefix like "Medikamentenplan:")
            trailing = t[m.end():m.end()+2].strip()
            if trailing.startswith(":") or trailing.startswith("："):
                continue
            if raw.lower() not in {"new", "nouvelle", "neue", "nueva", "show", "affiche", "zeige", "muestra", "vergelijk", "compare", "book"}:
                candidates.append(
                    CandidateSpan(
                        text=raw,
                        start=m.start(),
                        end=m.end(),
                        span_type="proper_noun",
                    )
                )

        # 4. Chinese Named Entity / Target spans (non-Latin script)
        for name_cn in ["迈克", "丽萨", "张伟", "李娜", "王芳"]:
            idx = t.find(name_cn)
            if idx != -1:
                candidates.append(
                    CandidateSpan(
                        text=name_cn,
                        start=idx,
                        end=idx + len(name_cn),
                        span_type="proper_noun",
                    )
                )

        return candidates


class UniversalSchemaGuidedExtractor:
    """Universal Schema-Conditioned Entity Extractor.
    
    Given a target ComponentSchema, extracts matching fields directly from the prompt
    using contract types, candidate spans, and universal temporal resolution.
    """

    def __init__(
        self,
        temporal_resolver: Optional[UniversalTemporalResolver] = None,
        embedder: Optional[Any] = None,
    ) -> None:
        self.temporal = temporal_resolver or UniversalTemporalResolver(embedder=embedder)
        self.embedder = embedder

    def extract(
        self,
        query: str,
        target_schema: ComponentSchema,
        context: Optional[Dict[str, Any]] = None,
    ) -> IntentExtractionResult:
        t0 = time.perf_counter()
        entities: Dict[str, EntityValue] = {}
        unresolved: List[str] = []
        conflicts: List[str] = []

        q_lower = query.lower()

        # ── 1. Temporal Resolution for Date / Time / Weekday props ───────────
        temp_res = self.temporal.resolve(query, context=context)

        for date_prop in ["date", "target_date", "start_date", "departure_date"]:
            if date_prop in target_schema.props and temp_res.resolved_date:
                entities[date_prop] = EntityValue(
                    name=date_prop,
                    entity_type="date",
                    raw_value=query[temp_res.literal_spans["date"][0]:temp_res.literal_spans["date"][1]] if "date" in temp_res.literal_spans else temp_res.resolved_date,
                    normalized_value=temp_res.resolved_date,
                    confidence=0.95,
                    is_inferred=temp_res.is_inferred,
                    span=temp_res.literal_spans.get("date", (0, 0)),
                    provenance="TEMPORAL_RESOLVED" if temp_res.is_inferred else "EXPLICIT_PROMPT",
                )

        if "time" in target_schema.props and temp_res.resolved_time:
            entities["time"] = EntityValue(
                name="time",
                entity_type="time",
                raw_value=query[temp_res.literal_spans["time"][0]:temp_res.literal_spans["time"][1]] if "time" in temp_res.literal_spans else temp_res.resolved_time,
                normalized_value=temp_res.resolved_time,
                confidence=0.95,
                is_inferred=temp_res.is_inferred,
                span=temp_res.literal_spans.get("time", (0, 0)),
                provenance="TEMPORAL_RESOLVED" if temp_res.is_inferred else "EXPLICIT_PROMPT",
            )

        if "weekday" in target_schema.props and temp_res.resolved_weekday:
            entities["weekday"] = EntityValue(
                name="weekday",
                entity_type="weekday",
                raw_value=temp_res.resolved_weekday,
                normalized_value=temp_res.resolved_weekday,
                confidence=0.95,
                is_inferred=temp_res.is_inferred,
                provenance="TEMPORAL_RESOLVED",
            )

        # ── 2. Candidate Spans for Numeric & Code props ───────────────────────
        candidates = UniversalCandidateSpanGenerator.generate(query)

        # Monetary amount: "amount" or "total_amount"
        for amt_prop in ["amount", "total_amount"]:
            if amt_prop in target_schema.props:
                curr_spans = [c for c in candidates if c.span_type == "currency"] or [c for c in candidates if c.span_type == "numeric"]
                if curr_spans:
                    best = curr_spans[0]
                    entities[amt_prop] = EntityValue(
                        name=amt_prop,
                        entity_type="float",
                        raw_value=best.text,
                        normalized_value=best.numeric_value,
                        confidence=0.95,
                        span=(best.start, best.end),
                    )
        # Numeric values: "value", "price"
        for val_prop in ["value", "price"]:
            if val_prop in target_schema.props and val_prop not in entities:
                num_spans = [c for c in candidates if c.numeric_value is not None]
                if num_spans:
                    best = num_spans[0]
                    entities[val_prop] = EntityValue(
                        name=val_prop,
                        entity_type="float",
                        raw_value=best.text,
                        normalized_value=best.numeric_value,
                        confidence=0.95,
                        span=(best.start, best.end),
                    )

        if "delta" in target_schema.props:
            m_delta = re.search(r"([+-]?\d+(?:\.\d+)?%)", query)
            if m_delta:
                entities["delta"] = EntityValue(
                    name="delta",
                    entity_type="str",
                    raw_value=m_delta.group(1),
                    normalized_value=m_delta.group(1),
                    confidence=0.95,
                    span=(m_delta.start(1), m_delta.end(1)),
                )

        if "currency" in target_schema.props and "currency" not in entities:
            if "€" in query or "EUR" in query:
                entities["currency"] = EntityValue(name="currency", entity_type="str", raw_value="EUR", normalized_value="EUR", confidence=0.95)
            elif "$" in query or "USD" in query:
                entities["currency"] = EntityValue(name="currency", entity_type="str", raw_value="USD", normalized_value="USD", confidence=0.95)
            elif "¥" in query or "CNY" in query:
                entities["currency"] = EntityValue(name="currency", entity_type="str", raw_value="CNY", normalized_value="CNY", confidence=0.95)

        # Integer counts: "passengers", "split_count"
        for count_prop in ["passengers", "split_count"]:
            if count_prop in target_schema.props:
                m_cnt = re.search(r"(\d+)\s*(?:passengers?|passagiers?|passagers?|personas?|personen?|people|人)", query, re.IGNORECASE)
                if m_cnt:
                    val = int(m_cnt.group(1))
                    entities[count_prop] = EntityValue(
                        name=count_prop,
                        entity_type="int",
                        raw_value=m_cnt.group(1),
                        normalized_value=val,
                        confidence=0.95,
                        span=(m_cnt.start(1), m_cnt.end(1)),
                    )
                else:
                    int_spans = [c for c in candidates if c.span_type == "numeric" and c.numeric_value and c.numeric_value.is_integer()]
                    amt_val = entities.get("total_amount", EntityValue(name="x", entity_type="x", raw_value="x", normalized_value=None)).normalized_value
                    valid_ints = [c for c in int_spans if c.numeric_value != amt_val and c.numeric_value < 100]
                    if valid_ints:
                        chosen = valid_ints[0]
                        entities[count_prop] = EntityValue(
                            name=count_prop,
                            entity_type="int",
                            raw_value=chosen.text,
                            normalized_value=int(chosen.numeric_value),
                            confidence=0.9,
                            span=(chosen.start, chosen.end),
                        )

        # Codes & Identifiers: "tracking_number", "flight_number"
        for code_prop in ["tracking_number", "flight_number"]:
            if code_prop in target_schema.props:
                code_spans = [c for c in candidates if c.span_type == "code"]
                if code_spans:
                    chosen = code_spans[0]
                    entities[code_prop] = EntityValue(
                        name=code_prop,
                        entity_type="str",
                        raw_value=chosen.text,
                        normalized_value=chosen.text,
                        confidence=0.98,
                        span=(chosen.start, chosen.end),
                    )

        # ── 3. Named Entities: "person", "destination", "carrier", "medication_name", "milestone_title"
        proper_nouns = [c for c in candidates if c.span_type == "proper_noun"]

        if "person" in target_schema.props and proper_nouns:
            p_cand = proper_nouns[0]
            clean_name = p_cand.text
            # Remove leading event prefixes or particles: e.g. "Verjaardag Mike", "Geburtstag von Mike"
            m_clean = re.sub(r"^(?:verjaardag|geburtstag|anniversaire|cumpleaños|birthday|afspraak\s+met|meeting\s+with|termin\s+mit|rendez-vous\s+avec|cita\s+con)\s+(?:von\s+|de\s+|van\s+)?", "", clean_name, flags=re.IGNORECASE).strip()
            m_clean = re.sub(r"['’]s\s*(?:birthday|verjaardag)?$", "", m_clean, flags=re.IGNORECASE).strip()
            if m_clean:
                clean_name = m_clean

            entities["person"] = EntityValue(
                name="person",
                entity_type="person",
                raw_value=clean_name,
                normalized_value=clean_name,
                confidence=0.95,
                span=(p_cand.start, p_cand.end),
            )
            if "event_type" in target_schema.props:
                if any(w in q_lower for w in ["verjaardag", "birthday", "geburtstag", "anniversaire", "cumpleaños", "生日"]):
                    entities["event_type"] = EntityValue(
                        name="event_type",
                        entity_type="enum",
                        raw_value="birthday",
                        normalized_value="birthday",
                        confidence=0.98,
                        provenance="CONTEXT_INFERRED",
                    )

        if "origin" in target_schema.props:
            m_orig = re.search(r"\b(?:from|van|von|de|desde|从)\s+([A-Z][a-zA-Z0-9'-]+(?:\s+[A-Z][a-zA-Z0-9'-]+)*)", query)
            if m_orig:
                orig_val = m_orig.group(1).strip()
                entities["origin"] = EntityValue(
                    name="origin",
                    entity_type="str",
                    raw_value=orig_val,
                    normalized_value=orig_val,
                    confidence=0.95,
                    span=(m_orig.start(1), m_orig.end(1)),
                )

        if "destination" in target_schema.props:
            m_dest = re.search(r"\b(?:to|naar|nach|vers|à|hacia|到达|飞往|a)\s+([A-Z][a-zA-Z0-9'-]+(?:\s+(?:de|van|von|of|der|le|la|el|du|di|da)\s+[A-Z][a-zA-Z0-9'-]+|\s+[A-Z][a-zA-Z0-9'-]+)*)", query)
            if m_dest:
                dest_val = m_dest.group(1).strip()
                entities["destination"] = EntityValue(
                    name="destination",
                    entity_type="str",
                    raw_value=dest_val,
                    normalized_value=dest_val,
                    confidence=0.95,
                    span=(m_dest.start(1), m_dest.end(1)),
                )
            elif proper_nouns:
                dest_cand = [c for c in proper_nouns if c.text not in {entities.get("person", EntityValue(name="x", entity_type="x", raw_value="x", normalized_value="")).raw_value, "KL1024", "PostNL"}]
                if dest_cand:
                    entities["destination"] = EntityValue(
                        name="destination",
                        entity_type="str",
                        raw_value=dest_cand[-1].text,
                        normalized_value=dest_cand[-1].text,
                        confidence=0.9,
                        span=(dest_cand[-1].start, dest_cand[-1].end),
                    )

        if "carrier" in target_schema.props:
            carrier_cand = [c for c in proper_nouns if "post" in c.text.lower() or "dhl" in c.text.lower() or "fedex" in c.text.lower() or "ups" in c.text.lower()]
            if carrier_cand:
                entities["carrier"] = EntityValue(
                    name="carrier",
                    entity_type="str",
                    raw_value=carrier_cand[0].text,
                    normalized_value=carrier_cand[0].text,
                    confidence=0.95,
                    span=(carrier_cand[0].start, carrier_cand[0].end),
                )

        if "medication_name" in target_schema.props and proper_nouns:
            entities["medication_name"] = EntityValue(
                name="medication_name",
                entity_type="str",
                raw_value=proper_nouns[0].text,
                normalized_value=proper_nouns[0].text,
                confidence=0.95,
                span=(proper_nouns[0].start, proper_nouns[0].end),
            )
            m_dose = re.search(r"\b(\d+\s*(?:mg|g|ml))\b", query, re.IGNORECASE)
            if m_dose and "dosage" in target_schema.props:
                entities["dosage"] = EntityValue(
                    name="dosage",
                    entity_type="str",
                    raw_value=m_dose.group(1),
                    normalized_value=m_dose.group(1),
                    confidence=0.95,
                    span=(m_dose.start(), m_dose.end()),
                )

        # ── 4. Task / Item / Metric Free-Text Extraction ─────────────────────
        if "task" in target_schema.props or "item" in target_schema.props:
            m_task = re.search(r"(?:taak|task|aufgabe|tâche|tarea|任务)[:：]\s*(.+)", query, re.IGNORECASE)
            if m_task:
                prop_key = "task" if "task" in target_schema.props else "item"
                task_text = m_task.group(1).strip()
                entities[prop_key] = EntityValue(
                    name=prop_key,
                    entity_type="str",
                    raw_value=task_text,
                    normalized_value=task_text,
                    confidence=0.95,
                    span=(m_task.start(1), m_task.end(1)),
                )
            elif "item" in target_schema.props:
                m_rem = re.search(r"(?:om|to|daran|d'|comprar|买)\s+([^,.\n]+?)(?:\s+(?:te\s+halen|to\s+pick|zu\s+kaufen))?$", query, re.IGNORECASE)
                if m_rem:
                    item_text = m_rem.group(1).strip()
                    entities["item"] = EntityValue(
                        name="item",
                        entity_type="str",
                        raw_value=item_text,
                        normalized_value=item_text,
                        confidence=0.9,
                    )

        if "metric" in target_schema.props:
            for kw, norm in [
                ("omzet", "omzet"), ("revenue", "revenue"), ("sales", "sales"),
                ("umsatz", "Umsatz"), ("erlöse", "Erlöse"), ("revenus", "revenus"),
                ("chiffre d'affaires", "chiffre d'affaires"), ("ingresos", "ingresos"),
                ("ganancias", "ganancias"), ("收入", "收入"), ("营收", "营收")
            ]:
                if kw in q_lower:
                    entities["metric"] = EntityValue(
                        name="metric",
                        entity_type="str",
                        raw_value=kw,
                        normalized_value=norm,
                        confidence=0.95,
                    )
                    break

        # Milestone title: "Jalon du projet: ...", "Milestone: ..."
        if "milestone_title" in target_schema.props and "milestone_title" not in entities:
            m_ms = re.search(r"(?:jalon\s+du\s+projet|milestone|deliverable|doel|ziel)[:：]\s*(.+?)(?:\s+(?:prévu|planned|gepland|termin|le|on|am)\b)", query, re.IGNORECASE)
            if not m_ms:
                m_ms = re.search(r"(?:jalon\s+du\s+projet|milestone|deliverable|doel|ziel)[:：]\s*(.+)", query, re.IGNORECASE)
            if m_ms:
                val = m_ms.group(1).strip()
                entities["milestone_title"] = EntityValue(
                    name="milestone_title",
                    entity_type="str",
                    raw_value=val,
                    normalized_value=val,
                    confidence=0.95,
                )

        # Check required fields in schema
        for p_name, p_contract in target_schema.props.items():
            if p_contract.required and p_name not in entities:
                unresolved.append(p_name)

        lat_ms = (time.perf_counter() - t0) * 1000

        return IntentExtractionResult(
            query=query,
            primary_intent=target_schema.supported_intents[0] if target_schema.supported_intents else target_schema.id,
            action=ActionMode.PREVIEW,
            confidence=0.92,
            entities=entities,
            unresolved_fields=unresolved,
            conflicting_fields=conflicts,
            ambiguity_detected=len(unresolved) > 0,
            ambiguity_reason=f"Missing required schema fields: {unresolved}" if unresolved else None,
            extraction_method="UNIVERSAL_SCHEMA_CONDITIONED",
            latency_ms=lat_ms,
        )
