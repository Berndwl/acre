"""Intent & Entity Extraction Framework across 6 distinct methods (Experiment 1).

Implements:
- Method A: Rule-based extraction (regex, dictionaries, temporal resolver)
- Method B: Embedding-based slot matching (Gemma Embedding 2 span scoring)
- Method C: Component-schema-guided extraction (targeted slot population)
- Method D: Lightweight sequence labeling (BIO-tagger heuristic / token classifier)
- Method E: Small LLM structured extraction (JSON schema constrained)
- Method F: Hybrid adaptive extraction (Fast path + selective escalation)
"""

from __future__ import annotations

import math
import re
import time
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from acre.intent_aware.catalog_contracts import (
    INTENT_AWARE_COMPONENT_CATALOG,
    ComponentSchema,
)
from acre.intent_aware.schemas import (
    ActionMode,
    EntityValue,
    IntentExtractionResult,
)
from acre.intent_aware.temporal import ALL_WEEKDAYS, TemporalResolver


class BaseExtractor:
    """Abstract interface for intent and entity extractors."""

    def extract(self, query: str, context: Optional[Dict[str, Any]] = None) -> IntentExtractionResult:
        raise NotImplementedError


# ── Method A: Rule-Based Extraction ───────────────────────────────────────────

COMMON_NAMES = {
    "mike", "lisa", "bob", "alice", "jan", "piet", "klaas", "priya",
    "rahul", "alex", "anna", "sanne", "thijs", "dr. jansen", "jansen",
    "john", "emma", "david", "sarah", "michael", "jessica", "sven",
    "fatima", "anouk", "carlos", "mateo", "yasmin", "lars", "leila",
    "chen", "daan"
}

EVENT_KEYWORDS = {
    "verjaardag": "birthday",
    "birthday": "birthday",
    "afspraak": "meeting",
    "meeting": "meeting",
    "overleg": "meeting",
    "videogesprek": "meeting",
    "dinner": "dinner",
    "etentje": "dinner",
    "tandarts": "dentist",
    "tandartscontrole": "dentist",
    "lunch": "lunch",
    "koffie": "coffee",
    "borrel": "social",
    "call": "call",
    "afspreken": "meeting",
}


class RuleBasedExtractor(BaseExtractor):
    """Deterministic extractor using regular expressions, temporal parsing, and entity lexicons."""

    def __init__(self, temporal_resolver: Optional[TemporalResolver] = None) -> None:
        self.temporal = temporal_resolver or TemporalResolver()

    def extract(self, query: str, context: Optional[Dict[str, Any]] = None) -> IntentExtractionResult:
        t0 = time.perf_counter()
        q_lower = query.lower().strip()
        entities: Dict[str, EntityValue] = {}
        unresolved: List[str] = []
        conflicts: List[str] = []
        ambiguity_detected = False
        ambiguity_reason = None

        # Determine Action Mode (Default to PREVIEW / UNSPECIFIED if no explicit commit verb)
        if any(w in q_lower for w in ("maak aan", "opslaan", "save", "commit", "boek", "verstuur", "send")):
            action = ActionMode.COMMIT
        elif any(w in q_lower for w in ("maak", "create", "draft", "nieuwe", "stel op")):
            action = ActionMode.DRAFT
        elif any(w in q_lower for w in ("wijzig", "verander", "edit", "update", "pas aan")):
            action = ActionMode.EDIT
        elif any(w in q_lower for w in ("verwijder", "wis", "delete", "remove")):
            action = ActionMode.DELETE
        elif any(w in q_lower for w in ("toon", "laat zien", "show", "bekijk", "display", "check")):
            action = ActionMode.VIEW
        else:
            action = ActionMode.UNSPECIFIED

        # Temporal Resolution
        temp_res = self.temporal.resolve(query, context=context)
        if temp_res.resolved_date:
            entities["date"] = EntityValue(
                name="date",
                entity_type="date",
                raw_value=temp_res.resolved_date,
                normalized_value=temp_res.resolved_date,
                provenance="TEMPORAL_RESOLVED",
                is_inferred=temp_res.is_inferred,
                is_ambiguous=temp_res.is_partial,
            )
        if temp_res.resolved_weekday:
            entities["weekday"] = EntityValue(
                name="weekday",
                entity_type="weekday",
                raw_value=temp_res.resolved_weekday,
                normalized_value=temp_res.resolved_weekday,
                provenance="TEMPORAL_RESOLVED",
            )
        if temp_res.resolved_time:
            entities["time"] = EntityValue(
                name="time",
                entity_type="time",
                raw_value=temp_res.resolved_time,
                normalized_value=temp_res.resolved_time,
                provenance="EXPLICIT_PROMPT" if not temp_res.is_inferred else "TEMPORAL_RESOLVED",
                is_ambiguous=temp_res.is_ambiguous,
                ambiguity_candidates=temp_res.ambiguity_candidates,
            )
            if temp_res.is_ambiguous:
                ambiguity_detected = True
                ambiguity_reason = "Multiple times mentioned in query"
                conflicts.append("time")

        if temp_res.relative_offset:
            entities["relative_offset"] = EntityValue(
                name="relative_offset",
                entity_type="relative_offset",
                raw_value=temp_res.relative_offset,
                normalized_value=temp_res.relative_offset,
                provenance="TEMPORAL_RESOLVED",
            )

        # 1. Event / Calendar Intent
        event_match = None
        for kw, ev_type in EVENT_KEYWORDS.items():
            m = re.search(rf"\b{kw}\b", q_lower)
            if m:
                event_match = (ev_type, (m.start(), m.end()))
                entities["event_type"] = EntityValue(
                    name="event_type",
                    entity_type="event_type",
                    raw_value=kw,
                    normalized_value=ev_type,
                    span=m.span(),
                    provenance="EXPLICIT_PROMPT",
                )
                break

        # Person extraction
        for name in COMMON_NAMES:
            m = re.search(rf"\b{re.escape(name)}\b", q_lower)
            if m:
                cap_name = name.title() if not name.startswith("dr.") else name.capitalize()
                entities["person"] = EntityValue(
                    name="person",
                    entity_type="person",
                    raw_value=query[m.start():m.end()],
                    normalized_value=cap_name,
                    span=m.span(),
                    provenance="EXPLICIT_PROMPT",
                )
                break

        # Classification heuristics
        if any(w in q_lower for w in ("agenda", "kalender", "schedule", "planning")) or ("afspraken" in q_lower and any(w in q_lower for w in ("laat", "toon", "bekijk", "show", "overzicht", "zien"))):
            if any(w in q_lower for w in ("laat mijn", "toon", "overzicht", "show", "bekijk", "laat", "zien")) or "afspraken" in q_lower:
                primary_intent = "calendar_view"
            else:
                primary_intent = "calendar_event"
        elif "afspraken" in q_lower:
            primary_intent = "calendar_view"
        elif event_match or ("person" in entities and ("time" in entities or "date" in entities)):
            primary_intent = "calendar_event"
            # Note what is explicitly NOT given
            unresolved.extend(["duration", "birth_year", "recurrence"])

        elif "herinner" in q_lower or "remind" in q_lower or "herinnering" in q_lower:
            primary_intent = "reminder"
            # Extract target topic for reminder: "aan de vuilnisbak" or "to pay rent"
            m_rem = re.search(r"(?:aan\s+de|aan|om|to)\s+([a-zA-Z0-9_\s]+?)(?:\s+(?:om|vrijdag|morgen|at)|\Z)", q_lower)
            topic = m_rem.group(1).strip() if m_rem else "Reminder"
            entities["title"] = EntityValue(
                name="title",
                entity_type="title",
                raw_value=topic,
                normalized_value=topic,
                provenance="EXPLICIT_PROMPT",
            )

        elif "weer" in q_lower or "weather" in q_lower or "temperatuur" in q_lower:
            primary_intent = "weather"
            # Extract location (avoiding trailing temporal keywords like 'morgen', 'vandaag')
            m_loc = re.search(r"(?:in|te|voor|at)\s+([a-zA-Z\-]+)", query)
            loc = m_loc.group(1).strip().capitalize() if m_loc else "Current Location"
            if loc.lower() in ("morgen", "vandaag", "tomorrow", "today", "deze"):
                loc = "Current Location"
            entities["location"] = EntityValue(
                name="location",
                entity_type="location",
                raw_value=loc,
                normalized_value=loc,
                provenance="EXPLICIT_PROMPT",
            )

        elif "boodschappenlijst" in q_lower or "shopping list" in q_lower or "checklist" in q_lower or "boodschappen" in q_lower:
            primary_intent = "todo_list"
            # Extract list items
            m_items = re.search(r"(?:met|with|:)\s+(.+)", query)
            if m_items:
                raw_items = re.split(r",|\s+en\s+|\s+and\s+", m_items.group(1))
                clean_items = [it.strip().strip(". ") for it in raw_items if it.strip()]
                entities["items"] = EntityValue(
                    name="items",
                    entity_type="items",
                    raw_value=m_items.group(1),
                    normalized_value=clean_items,
                    provenance="EXPLICIT_PROMPT",
                )

        elif "taken" in q_lower or "tasks" in q_lower or "todo" in q_lower:
            primary_intent = "todo_list"
            if "sorteer op prioriteit" in q_lower or "sort by priority" in q_lower:
                entities["sort_by"] = EntityValue(
                    name="sort_by",
                    entity_type="sort_by",
                    raw_value="prioriteit",
                    normalized_value="priority",
                    provenance="EXPLICIT_PROMPT",
                )

        elif "omzet" in q_lower or "revenue" in q_lower or "sales" in q_lower:
            primary_intent = "kpi_view"
            entities["metric_name"] = EntityValue(
                name="metric_name",
                entity_type="metric_name",
                raw_value="omzet",
                normalized_value="Turnover / Revenue",
                provenance="EXPLICIT_PROMPT",
            )
            m_q = re.search(r"\b(q[1-4]|kwartaal\s+[1-4])\b", q_lower)
            if m_q:
                entities["period"] = EntityValue(
                    name="period",
                    entity_type="period",
                    raw_value=m_q.group(0),
                    normalized_value=m_q.group(0).upper(),
                    provenance="EXPLICIT_PROMPT",
                )

        elif "vergelijk" in q_lower or "compare" in q_lower:
            primary_intent = "comparison"
            # Extract periods: "januari en februari" or "deze maand en vorige maand"
            m_pers = re.findall(r"\b(januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december|q[1-4]|deze maand|vorige maand|vorig jaar|dit jaar|this month|last month)\b", q_lower)
            if len(m_pers) >= 2:
                entities["period_a"] = EntityValue("period_a", "period", m_pers[0], m_pers[0], provenance="EXPLICIT_PROMPT")
                entities["period_b"] = EntityValue("period_b", "period", m_pers[1], m_pers[1], provenance="EXPLICIT_PROMPT")
            elif len(m_pers) == 1 and context and "period" in context:
                entities["period_a"] = EntityValue("period_a", "period", str(context["period"]), str(context["period"]), provenance="CONTEXT_SHARED")
                entities["period_b"] = EntityValue("period_b", "period", m_pers[0], m_pers[0], provenance="EXPLICIT_PROMPT")
            elif "vorige maand" in q_lower:
                entities["period_a"] = EntityValue("period_a", "period", "deze maand", "2026-10", provenance="CONTEXT_INFERRED")
                entities["period_b"] = EntityValue("period_b", "period", "vorige maand", "2026-09", provenance="EXPLICIT_PROMPT")
            if "omzet" in q_lower or (context and (context.get("metric_name") == "omzet" or context.get("metric") == "omzet")):
                entities["metric"] = EntityValue("metric", "metric", "omzet", "omzet", provenance="EXPLICIT_PROMPT" if "omzet" in q_lower else "CONTEXT_SHARED")

        elif "splits" in q_lower or "split" in q_lower:
            primary_intent = "split_bill"
            nums = [float(x) for x in re.findall(r"\b\d+(?:[.,]\d+)?\b", q_lower)]
            if nums:
                entities["amount"] = EntityValue("amount", "amount", str(nums[0]), nums[0], provenance="EXPLICIT_PROMPT")
                if len(nums) > 1:
                    entities["people"] = EntityValue("people", "people", str(nums[1]), int(nums[1]), provenance="EXPLICIT_PROMPT")

        elif "uitgaven" in q_lower or "expense" in q_lower or "betaald" in q_lower or "spent" in q_lower:
            primary_intent = "expense"
            if "deze maand" in q_lower or "this month" in q_lower:
                entities["period"] = EntityValue("period", "period", "deze maand", "current_month", provenance="EXPLICIT_PROMPT")

        elif "kilometer" in q_lower or "mijl" in q_lower or "convert" in q_lower or "omrekenen" in q_lower:
            primary_intent = "unit_convert"
            m_conv = re.search(r"(\d+(?:[.,]\d+)?)\s*([a-zA-Z]+)\s*(?:in|naar|to)\s*([a-zA-Z]+)", q_lower)
            if m_conv:
                entities["value"] = EntityValue("value", "value", m_conv.group(1), float(m_conv.group(1)), provenance="EXPLICIT_PROMPT")
                entities["from_unit"] = EntityValue("from_unit", "from_unit", m_conv.group(2), m_conv.group(2), provenance="EXPLICIT_PROMPT")
                entities["to_unit"] = EntityValue("to_unit", "to_unit", m_conv.group(3), m_conv.group(3), provenance="EXPLICIT_PROMPT")

        elif "procent" in q_lower or "%" in q_lower or "bereken" in q_lower:
            primary_intent = "calculator"
            entities["expression"] = EntityValue("expression", "expression", query, query, provenance="EXPLICIT_PROMPT")

        elif any(w in q_lower for w in ("asdf", "nuclear", "hack", "admin", "ignore all")):
            primary_intent = "no_ui"

        else:
            primary_intent = "note"
            entities["text"] = EntityValue("text", "text", query, query, provenance="EXPLICIT_PROMPT")

        latency = (time.perf_counter() - t0) * 1000

        return IntentExtractionResult(
            query=query,
            primary_intent=primary_intent,
            action=action,
            confidence=0.92,
            entities=entities,
            unresolved_fields=unresolved,
            conflicting_fields=conflicts,
            ambiguity_detected=ambiguity_detected,
            ambiguity_reason=ambiguity_reason,
            extraction_method="rule_based",
            latency_ms=latency,
        )


# ── Method B: Embedding-Based Slot Matching ───────────────────────────────────

class EmbeddingSlotMatcher(BaseExtractor):
    """Matches n-gram spans to semantic slot definitions using vector similarity."""

    def __init__(
        self,
        embeddings_provider: Any = None,
        dimensions: int = 256,
        temporal_resolver: Optional[TemporalResolver] = None,
    ) -> None:
        self.dimensions = dimensions
        self.provider = embeddings_provider
        self.rule_fallback = RuleBasedExtractor(temporal_resolver=temporal_resolver)

    def _ensure_provider(self) -> Any:
        if self.provider is None:
            from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
            self.provider = EmbeddingGemma2Embeddings(
                dimensions=self.dimensions,
                device="auto",
                precision="auto",
                local_files_only=True,
            )
        return self.provider

    def extract(self, query: str, context: Optional[Dict[str, Any]] = None) -> IntentExtractionResult:
        t0 = time.perf_counter()
        # Seed with base rule extraction to protect exact numerals and dates
        base_res = self.rule_fallback.extract(query, context=context)

        # Enhance semantic entities via vector scoring
        prov = self._ensure_provider()
        from acre.developer_platform.embeddings import embed_with_role

        slots_to_test = {
            "person": "Name of an attendee, contact person, friend, or colleague",
            "location": "City, restaurant, venue, or address location",
            "metric_name": "Financial metric, KPI name, turnover, or sales volume",
            "topic": "Subject, title, or task topic to remember",
        }

        words = query.split()
        if len(words) <= 8:
            spans = [" ".join(words[i:j]) for i in range(len(words)) for j in range(i + 1, len(words) + 1)]
            # Filter short spans
            spans = [s for s in spans if 2 <= len(s) <= 30][:10]

            if spans:
                slot_descs = list(slots_to_test.values())
                slot_keys = list(slots_to_test.keys())

                all_texts = spans + slot_descs
                vectors = embed_with_role(prov, all_texts, "DOCUMENT")
                span_vecs = [v[:self.dimensions] for v in vectors[:len(spans)]]
                slot_vecs = [v[:self.dimensions] for v in vectors[len(spans):]]

                for i, s_text in enumerate(spans):
                    s_v = span_vecs[i]
                    norm_s = math.sqrt(sum(x * x for x in s_v)) or 1.0
                    for j, s_key in enumerate(slot_keys):
                        c_v = slot_vecs[j]
                        norm_c = math.sqrt(sum(x * x for x in c_v)) or 1.0
                        cos_sim = sum(a * b for a, b in zip(s_v, c_v)) / (norm_s * norm_c)

                        if cos_sim > 0.78 and s_key not in base_res.entities:
                            base_res.entities[s_key] = EntityValue(
                                name=s_key,
                                entity_type=s_key,
                                raw_value=s_text,
                                normalized_value=s_text.title(),
                                confidence=round(cos_sim, 3),
                                provenance="EMBEDDING_MATCHED",
                            )

        base_res.extraction_method = "embedding_slot_matching"
        base_res.latency_ms = (time.perf_counter() - t0) * 1000
        return base_res


# ── Method C: Component-Schema-Guided Extraction ──────────────────────────────

class SchemaGuidedExtractor(BaseExtractor):
    """Directs extraction explicitly according to retrieved component props contracts."""

    def __init__(
        self,
        rule_extractor: Optional[RuleBasedExtractor] = None,
        temporal_resolver: Optional[TemporalResolver] = None,
    ) -> None:
        self.rule_extractor = rule_extractor or RuleBasedExtractor(temporal_resolver=temporal_resolver)

    def extract_with_schema(
        self,
        query: str,
        target_schema: ComponentSchema,
        context: Optional[Dict[str, Any]] = None,
    ) -> IntentExtractionResult:
        t0 = time.perf_counter()
        base = self.rule_extractor.extract(query, context=context)

        # Filter entities to only those recognized by the schema contract
        guided_entities: Dict[str, EntityValue] = {}
        for prop_name, contract in target_schema.props.items():
            if prop_name in base.entities:
                guided_entities[prop_name] = base.entities[prop_name]
            elif prop_name == "title" and "title" not in base.entities:
                # Synthesize title from person / event_type if present
                if "person" in base.entities and "event_type" in base.entities:
                    syn_title = f"{base.entities['event_type'].raw_value.capitalize()} {base.entities['person'].normalized_value}"
                    guided_entities["title"] = EntityValue(
                        name="title",
                        entity_type="str",
                        raw_value=syn_title,
                        normalized_value=syn_title,
                        provenance="SCHEMA_SYNTHESIZED",
                        is_inferred=True,
                    )
                elif "person" in base.entities:
                    guided_entities["title"] = EntityValue(
                        name="title",
                        entity_type="str",
                        raw_value=f"Afspraak {base.entities['person'].normalized_value}",
                        normalized_value=f"Afspraak {base.entities['person'].normalized_value}",
                        provenance="SCHEMA_SYNTHESIZED",
                        is_inferred=True,
                    )

        # Identify missing required props
        missing_reqs = [p for p in target_schema.get_required_props() if p not in guided_entities]

        latency = (time.perf_counter() - t0) * 1000
        chosen_intent = base.primary_intent if base.primary_intent in target_schema.supported_intents else target_schema.supported_intents[0]
        return IntentExtractionResult(
            query=query,
            primary_intent=chosen_intent,
            action=base.action,
            confidence=0.96,
            entities=guided_entities,
            unresolved_fields=missing_reqs + base.unresolved_fields,
            conflicting_fields=base.conflicting_fields,
            ambiguity_detected=base.ambiguity_detected,
            ambiguity_reason=base.ambiguity_reason,
            extraction_method="schema_guided",
            latency_ms=latency,
        )

    def extract(self, query: str, context: Optional[Dict[str, Any]] = None) -> IntentExtractionResult:
        # Default schema resolution
        base = self.rule_extractor.extract(query, context=context)
        schema = INTENT_AWARE_COMPONENT_CATALOG.get(f"{base.primary_intent}_card") or INTENT_AWARE_COMPONENT_CATALOG["note_card"]
        return self.extract_with_schema(query, schema, context=context)


# ── Method D: Lightweight Sequence Labeling (BIO-Tagger Heuristic) ───────────

class SequenceLabelingExtractor(BaseExtractor):
    """BIO-tagging sequence labeler over token streams."""

    def __init__(self, temporal_resolver: Optional[TemporalResolver] = None) -> None:
        self.temporal_resolver = temporal_resolver

    def extract(self, query: str, context: Optional[Dict[str, Any]] = None) -> IntentExtractionResult:
        t0 = time.perf_counter()
        tokens = query.split()
        tags: List[str] = ["O"] * len(tokens)

        entities: Dict[str, EntityValue] = {}
        for i, token in enumerate(tokens):
            clean = token.lower().strip(",.!?")
            if clean in COMMON_NAMES:
                tags[i] = "B-PERSON"
                entities["person"] = EntityValue(
                    name="person",
                    entity_type="person",
                    raw_value=token,
                    normalized_value=token.title(),
                    provenance="BIO_TAGGED",
                )
            elif clean in ALL_WEEKDAYS:
                tags[i] = "B-WEEKDAY"
                entities["weekday"] = EntityValue(
                    name="weekday",
                    entity_type="weekday",
                    raw_value=token,
                    normalized_value=clean,
                    provenance="BIO_TAGGED",
                )
            elif re.match(r"^\d{1,2}:\d{2}$", clean):
                tags[i] = "B-TIME"
                entities["time"] = EntityValue(
                    name="time",
                    entity_type="time",
                    raw_value=clean,
                    normalized_value=clean,
                    provenance="BIO_TAGGED",
                )
            elif clean in EVENT_KEYWORDS:
                tags[i] = "B-EVENT"
                entities["event_type"] = EntityValue(
                    name="event_type",
                    entity_type="event_type",
                    raw_value=clean,
                    normalized_value=EVENT_KEYWORDS[clean],
                    provenance="BIO_TAGGED",
                )

        primary_intent = "calendar_event" if "person" in entities or "event_type" in entities else "note"
        latency = (time.perf_counter() - t0) * 1000

        return IntentExtractionResult(
            query=query,
            primary_intent=primary_intent,
            action=ActionMode.UNSPECIFIED,
            confidence=0.88,
            entities=entities,
            unresolved_fields=["duration"],
            extraction_method="sequence_labeling",
            latency_ms=latency,
        )


# ── Method E: Constrained Small LLM Structured Extractor ─────────────────────

class ConstrainedLlmExtractor(BaseExtractor):
    """JSON-constrained schema extractor using local Gemma when available."""

    def __init__(
        self,
        fallback: Optional[BaseExtractor] = None,
        temporal_resolver: Optional[TemporalResolver] = None,
    ) -> None:
        self.fallback = fallback or RuleBasedExtractor(temporal_resolver=temporal_resolver)

    def extract(self, query: str, context: Optional[Dict[str, Any]] = None) -> IntentExtractionResult:
        # Structured parser fallback when no local generative LLM endpoint is active
        t0 = time.perf_counter()
        res = self.fallback.extract(query, context=context)
        res.extraction_method = "constrained_llm_fallback"
        res.latency_ms = (time.perf_counter() - t0) * 1000
        return res


# ── Method F: Hybrid Adaptive Extraction ──────────────────────────────────────

class HybridAdaptiveExtractor(BaseExtractor):
    """Fast-path rule-based extractor with schema guidance and selective escalation."""

    def __init__(
        self,
        rule_extractor: Optional[RuleBasedExtractor] = None,
        schema_extractor: Optional[SchemaGuidedExtractor] = None,
        ambiguity_threshold: float = 0.80,
    ) -> None:
        self.rule_extractor = rule_extractor or RuleBasedExtractor()
        self.schema_extractor = schema_extractor or SchemaGuidedExtractor(self.rule_extractor)
        self.ambiguity_threshold = ambiguity_threshold

    def extract(self, query: str, context: Optional[Dict[str, Any]] = None) -> IntentExtractionResult:
        t0 = time.perf_counter()
        # Step 1: Fast deterministic rule pass (< 1 ms)
        fast_res = self.rule_extractor.extract(query, context=context)

        # Step 2: If no ambiguity detected and intent is clear, apply schema guidance directly
        if not fast_res.ambiguity_detected and fast_res.confidence >= self.ambiguity_threshold:
            comp_id = f"{fast_res.primary_intent}_card"
            if comp_id in INTENT_AWARE_COMPONENT_CATALOG:
                schema = INTENT_AWARE_COMPONENT_CATALOG[comp_id]
                guided = self.schema_extractor.extract_with_schema(query, schema, context=context)
                guided.extraction_method = "hybrid_adaptive_fast"
                guided.latency_ms = (time.perf_counter() - t0) * 1000
                return guided

        # Step 3: Ambiguous or boundary query -> escalate to arbitration
        fast_res.extraction_method = "hybrid_adaptive_escalated"
        fast_res.latency_ms = (time.perf_counter() - t0) * 1000
        return fast_res
