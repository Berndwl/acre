"""Temporal and Numerical Semantics (Phase 6, Experiment 8).

Integrates two-stage temporal understanding with structured semantic graph nodes:
- Stage A: Multilingual Semantic Temporal Interpretation -> intermediate concepts
- Stage B: Deterministic Calendar Arithmetic -> ISO dates, times, durations, offsets
- Interval extraction: e.g. "from 14:00 to 16:30" -> start_time & end_time
- Durations & Offsets: e.g. "one hour before" -> -PT1H
- Deterministic reference datetime: 2026-10-16 09:00:00 Europe/Amsterdam
"""

from __future__ import annotations

import datetime
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from acre.structured_semantics.canonical_graph import (
    ProvenanceType,
    SemanticNode,
    SemanticNodeType,
)
from acre.universal_semantic.universal_temporal import UniversalTemporalResolver


@dataclass
class StructuredTemporalResolution:
    date_node: Optional[SemanticNode] = None
    start_time_node: Optional[SemanticNode] = None
    end_time_node: Optional[SemanticNode] = None
    duration_node: Optional[SemanticNode] = None
    offset_node: Optional[SemanticNode] = None
    recurrence: Optional[str] = None
    latency_ms: float = 0.0


class StructuredTemporalSemanticsEngine:
    """Extracts and resolves temporal entities into Canonical Semantic Graph nodes."""

    def __init__(
        self,
        reference_datetime: Optional[datetime.datetime] = None,
        default_timezone: str = "Europe/Amsterdam",
    ) -> None:
        self.ref_datetime = reference_datetime or datetime.datetime(2026, 10, 16, 9, 0, 0)
        self.timezone = default_timezone
        self.base_resolver = UniversalTemporalResolver(
            reference_datetime=self.ref_datetime,
            default_timezone=self.timezone,
        )

    def resolve(self, query: str) -> StructuredTemporalResolution:
        t0 = time.perf_counter()
        res = StructuredTemporalResolution()

        # 1. Base temporal resolution for primary date and time
        base_res = self.base_resolver.resolve(query)

        m_rel_days = re.search(r"\b(?:over\s+(?:twee|2)\s+dagen|in\s+(?:two|2)\s+days|in\s+(?:zwei|2)\s+Tagen|dans\s+(?:deux|2)\s+jours|en\s+(?:dos|2)\s+días|两天后)\b", query, re.IGNORECASE)
        if m_rel_days:
            target_dt = self.ref_datetime.date() + datetime.timedelta(days=2)
            d_str = target_dt.isoformat()
            res.date_node = SemanticNode(
                id=f"date_{d_str.replace('-', '')}",
                node_type=SemanticNodeType.DATE,
                value=d_str,
                raw_text=m_rel_days.group(0),
                span=(m_rel_days.start(), m_rel_days.end()),
                provenance=ProvenanceType.TEMPORAL_RESOLVED,
                confidence=0.98,
            )
        elif base_res.resolved_date:
            res.date_node = SemanticNode(
                id=f"date_{base_res.resolved_date.replace('-', '')}",
                node_type=SemanticNodeType.DATE,
                value=base_res.resolved_date,
                raw_text=query[base_res.literal_spans["date"][0]:base_res.literal_spans["date"][1]] if "date" in base_res.literal_spans else base_res.resolved_date,
                span=base_res.literal_spans.get("date", (0, 0)),
                provenance=ProvenanceType.TEMPORAL_RESOLVED if base_res.is_inferred else ProvenanceType.EXPLICIT_PROMPT,
                confidence=0.98,
            )

        # 2. Time Intervals: e.g. "van 14:00 tot 16:30", "from 14:00 to 16:30", "de 14h00 à 16h30"
        interval_pat = r"\b(?:van|from|von|de|从)\s+([01]?\d|2[0-3])[:h.]([0-5]\d)\s+(?:tot|to|bis|à|hasta|到)\s+([01]?\d|2[0-3])[:h.]([0-5]\d)\b"
        m_int = re.search(interval_pat, query, re.IGNORECASE)
        if m_int:
            sh, sm = int(m_int.group(1)), int(m_int.group(2))
            eh, em = int(m_int.group(3)), int(m_int.group(4))
            start_str = f"{sh:02d}:{sm:02d}"
            end_str = f"{eh:02d}:{em:02d}"

            res.start_time_node = SemanticNode(
                id=f"time_{start_str.replace(':', '')}",
                node_type=SemanticNodeType.TIME,
                value=start_str,
                raw_text=start_str,
                span=(m_int.start(1), m_int.end(2)),
                provenance=ProvenanceType.EXPLICIT_PROMPT,
                confidence=0.98,
                attributes={"is_interval_start": True},
            )
            res.end_time_node = SemanticNode(
                id=f"time_{end_str.replace(':', '')}",
                node_type=SemanticNodeType.TIME,
                value=end_str,
                raw_text=end_str,
                span=(m_int.start(3), m_int.end(4)),
                provenance=ProvenanceType.EXPLICIT_PROMPT,
                confidence=0.98,
                attributes={"is_interval_end": True},
            )
        elif base_res.resolved_time:
            res.start_time_node = SemanticNode(
                id=f"time_{base_res.resolved_time.replace(':', '')}",
                node_type=SemanticNodeType.TIME,
                value=base_res.resolved_time,
                raw_text=query[base_res.literal_spans["time"][0]:base_res.literal_spans["time"][1]] if "time" in base_res.literal_spans else base_res.resolved_time,
                span=base_res.literal_spans.get("time", (0, 0)),
                provenance=ProvenanceType.TEMPORAL_RESOLVED if base_res.is_inferred else ProvenanceType.EXPLICIT_PROMPT,
                confidence=0.98,
            )

        # 3. Relative Reminder Offsets: e.g. "een uur van tevoren", "1 hour before", "提前一小时"
        rel_offsets = [
            (r"\b(?:een\s*uur|one\s*hour|eine\s*stunde|une\s*heure|una\s*hora|1\s*uur|1\s*hour|1\s*h)\s*(?:van\s*tevoren|before|vorher|avant|antes)\b", "-PT1H"),
            (r"\b30\s*(?:minuten?|minutes?|minutos?)\s*(?:van\s*tevoren|before|vorher|avant|antes)\b", "-PT30M"),
            (r"\b15\s*(?:minuten?|minutes?|minutos?)\s*(?:van\s*tevoren|before|vorher|avant|antes)\b", "-PT15M"),
            (r"提前一小时", "-PT1H"),
            (r"提前30分钟", "-PT30M"),
            (r"提前15分钟", "-PT15M"),
        ]
        for pat, iso_dur in rel_offsets:
            m_off = re.search(pat, query, re.IGNORECASE)
            if m_off:
                res.offset_node = SemanticNode(
                    id=f"offset_{iso_dur.replace('-', '').replace('PT', '').lower()}",
                    node_type=SemanticNodeType.DURATION,
                    value=iso_dur,
                    raw_text=m_off.group(0),
                    span=(m_off.start(), m_off.end()),
                    provenance=ProvenanceType.EXPLICIT_PROMPT,
                    confidence=0.98,
                    attributes={"direction": "BEFORE"},
                )
                break

        res.latency_ms = (time.perf_counter() - t0) * 1000
        return res
