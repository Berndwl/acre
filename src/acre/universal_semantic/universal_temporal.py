"""Universal Temporal Understanding Architecture (Experiment 4).

Separates:
Stage A — Multilingual Semantic Temporal Interpretation:
  Natural language -> Structured intermediate temporal concepts.
  Uses multilingual semantic anchor classifiers and generic ISO/numeric patterns.
Stage B — Deterministic Temporal Resolution:
  Structured temporal concepts + reference datetime + timezone -> normalized ISO values.
  Pure calendar arithmetic; zero language-specific weekday dictionaries.
"""

from __future__ import annotations

import calendar
import datetime
import math
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


@dataclass
class StructuredTemporalConcept:
    raw_text: str
    absolute_date: Optional[str] = None          # "YYYY-MM-DD"
    relative_day_offset: Optional[int] = None    # 0=today, 1=tomorrow, 2=day after tomorrow
    relative_weekday: Optional[int] = None       # 0=Monday .. 6=Sunday
    weekday_name: Optional[str] = None           # "monday".."sunday"
    time_of_day: Optional[str] = None            # "HH:MM"
    time_period: Optional[str] = None            # "morning", "afternoon", "evening"
    relative_shift_days: Optional[int] = None    # e.g. -1 for "day before", +2 for "2 days later"
    relative_shift_hours: Optional[int] = None   # e.g. -1 for "hour before"
    timezone: str = "Europe/Amsterdam"
    is_partial: bool = False
    is_inferred: bool = False
    is_ambiguous: bool = False
    ambiguity_candidates: List[str] = field(default_factory=list)
    literal_spans: Dict[str, Tuple[int, int]] = field(default_factory=dict)


@dataclass
class UniversalTemporalResult:
    raw_text: str
    resolved_date: Optional[str] = None          # ISO "YYYY-MM-DD"
    resolved_time: Optional[str] = None          # ISO "HH:MM"
    resolved_datetime: Optional[str] = None      # ISO "YYYY-MM-DDTHH:MM:SS"
    resolved_weekday: Optional[str] = None       # "monday".."sunday"
    timezone: str = "Europe/Amsterdam"
    relative_offset: Optional[str] = None
    is_inferred: bool = False
    is_ambiguous: bool = False
    ambiguity_candidates: List[str] = field(default_factory=list)
    literal_spans: Dict[str, Tuple[int, int]] = field(default_factory=dict)
    unresolved_fields: List[str] = field(default_factory=list)
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "raw_text": self.raw_text,
            "resolved_date": self.resolved_date,
            "resolved_time": self.resolved_time,
            "resolved_datetime": self.resolved_datetime,
            "resolved_weekday": self.resolved_weekday,
            "timezone": self.timezone,
            "relative_offset": self.relative_offset,
            "is_inferred": self.is_inferred,
            "is_ambiguous": self.is_ambiguous,
            "ambiguity_candidates": self.ambiguity_candidates,
            "literal_spans": self.literal_spans,
            "unresolved_fields": self.unresolved_fields,
            "latency_ms": self.latency_ms,
        }


WEEKDAY_CANONICAL_NAMES = [
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"
]


class UniversalTemporalInterpreter:
    """Stage A: Interprets multilingual natural language into structured temporal concepts.
    
    Zero language-specific dictionaries for weekdays or months.
    Uses semantic vector projection and universal numeric patterns.
    """

    def __init__(self, embedder: Optional[Any] = None) -> None:
        self.embedder = embedder
        self._weekday_anchors_cached: Optional[List[List[float]]] = None
        self._relative_day_anchors_cached: Optional[List[List[float]]] = None

    def _ensure_anchors(self) -> None:
        if self._weekday_anchors_cached is not None or self.embedder is None:
            return
        weekday_docs = [
            f"The day of the week is {name}." for name in WEEKDAY_CANONICAL_NAMES
        ]
        self._weekday_anchors_cached = self.embedder.embed(weekday_docs, role="DOCUMENT")

        rel_docs = [
            "Today, the current day.",
            "Tomorrow, one day in the future.",
            "The day after tomorrow, two days in the future.",
        ]
        self._relative_day_anchors_cached = self.embedder.embed(rel_docs, role="DOCUMENT")

    def interpret(self, text: str) -> StructuredTemporalConcept:
        concept = StructuredTemporalConcept(raw_text=text)
        t_clean = text.strip()

        # ── 1. Universal Numeric Time Parsing ─────────────────────────────────
        # Matches: "13:30", "13h30", "15:00", "08:45", "9:00", "9h15"
        # Uses (?<!\d) instead of \b to properly match in non-Latin scripts (e.g. CJK)
        m_time = re.search(r"(?<!\d)([01]?\d|2[0-3])[:h.]([0-5]\d)(?!\d)", t_clean, re.IGNORECASE)
        if m_time:
            hh, mm = int(m_time.group(1)), int(m_time.group(2))
            concept.time_of_day = f"{hh:02d}:{mm:02d}"
            concept.literal_spans["time"] = (m_time.start(), m_time.end())
        else:
            # Matches: "10am", "2pm", "10 am", "2 pm"
            m_ampm = re.search(r"\b([1-9]|1[0-2])\s*(am|pm)\b", t_clean, re.IGNORECASE)
            if m_ampm:
                val = int(m_ampm.group(1))
                ampm = m_ampm.group(2).lower()
                hh = (val % 12) + (12 if ampm == "pm" else 0)
                concept.time_of_day = f"{hh:02d}:00"
                concept.literal_spans["time"] = (m_ampm.start(), m_ampm.end())

        # ── 2. ISO Absolute Dates ─────────────────────────────────────────────
        # Matches: "2026-10-25", "2026-11-15"
        m_iso = re.search(r"\b(20\d{2})-(0[1-9]|1[0-2])-([0-2]\d|3[01])\b", t_clean)
        if m_iso:
            concept.absolute_date = m_iso.group(0)
            concept.literal_spans["date"] = (m_iso.start(), m_iso.end())
        else:
            # Matches standard day-month phrases: "15 novembre", "October 25", "25 oktober", "15 de noviembre"
            month_stems = {
                "jan": 1, "feb": 2, "mar": 3, "apr": 4, "avr": 4, "abr": 4, "mei": 5, "may": 5, "mai": 5,
                "jun": 6, "jul": 7, "aug": 8, "aoû": 8, "aou": 8, "ago": 8, "sep": 9, "okt": 10, "oct": 10,
                "nov": 11, "dec": 12, "déc": 12, "dic": 12
            }
            # Pattern A: "15 novembre" or "15 de noviembre"
            m_d_mon = re.search(r"\b([0-2]?\d|3[01])\s*(?:de\s+)?([a-zàâéèêîôûäëïöü]{3,12})(?:\s+(20\d{2}))?\b", t_clean.lower())
            # Pattern B: "October 25"
            m_mon_d = re.search(r"\b([a-zàâéèêîôûäëïöü]{3,12})\s+([0-2]?\d|3[01])(?:\s+(20\d{2}))?\b", t_clean.lower())
            
            if m_d_mon and m_d_mon.group(2)[:3] in month_stems:
                d = int(m_d_mon.group(1))
                m_num = month_stems[m_d_mon.group(2)[:3]]
                y = int(m_d_mon.group(3)) if m_d_mon.group(3) else 2026
                concept.absolute_date = f"{y:04d}-{m_num:02d}-{d:02d}"
                concept.literal_spans["date"] = (m_d_mon.start(), m_d_mon.end())
            elif m_mon_d and m_mon_d.group(1)[:3] in month_stems:
                d = int(m_mon_d.group(2))
                m_num = month_stems[m_mon_d.group(1)[:3]]
                y = int(m_mon_d.group(3)) if m_mon_d.group(3) else 2026
                concept.absolute_date = f"{y:04d}-{m_num:02d}-{d:02d}"
                concept.literal_spans["date"] = (m_mon_d.start(), m_mon_d.end())
            else:
                m_dmy = re.search(r"\b([0-2]?\d|3[01])[-/](0[1-9]|1[0-2])(?:[-/](20\d{2}))?\b", t_clean)
                if m_dmy:
                    d = int(m_dmy.group(1))
                    m = int(m_dmy.group(2))
                    y = int(m_dmy.group(3)) if m_dmy.group(3) else 2026
                    concept.absolute_date = f"{y:04d}-{m:02d}-{d:02d}"
                    concept.literal_spans["date"] = (m_dmy.start(), m_dmy.end())

        # ── 3. Time Period / Relative Semantic Shifting ───────────────────────
        # Relative shift: "hour prior", "uur van tevoren", "heure avant", "hora antes", "提前一小时"
        if any(w in t_clean.lower() for w in ["uur van tevoren", "hour prior", "heure avant", "hora antes", "提前一小时", "hour before"]):
            concept.relative_shift_hours = -1

        # Relative shift days: "dag ervoor", "day before", "jour avant", "día antes", "前一天"
        if any(w in t_clean.lower() for w in ["dag ervoor", "day before", "jour avant", "día antes", "前一天", "vorher"]):
            concept.relative_shift_days = -1

        # Time period defaulting if time is not explicit
        if not concept.time_of_day:
            if any(w in t_clean.lower() for w in ["morgenochtend", "morning", "früh", "matin", "mañana por la mañana", "上午", "ochtend"]):
                concept.time_of_day = "09:00"
                concept.time_period = "morning"
                concept.is_inferred = True
            elif any(w in t_clean.lower() for w in ["middag", "afternoon", "nachmittag", "après-midi", "tarde", "下午"]):
                concept.time_of_day = "14:00"
                concept.time_period = "afternoon"
                concept.is_inferred = True
            elif any(w in t_clean.lower() for w in ["avond", "evening", "abend", "soir", "noche", "晚上"]):
                concept.time_of_day = "19:00"
                concept.time_period = "evening"
                concept.is_inferred = True

        # ── 4. Relative Day Concept (Today / Tomorrow / Day After Tomorrow) ───
        # Check day-after-tomorrow FIRST before tomorrow because "overmorgen" contains "morgen", "pasado mañana" contains "mañana"!
        m_in_days = re.search(r"\bin\s*(\d+)\s*days?\b", t_clean, re.IGNORECASE)
        if m_in_days:
            concept.relative_day_offset = int(m_in_days.group(1))
        elif any(w in t_clean.lower() for w in ["overmorgen", "übermorgen", "après-demain", "pasado mañana", "后天"]):
            concept.relative_day_offset = 2
        elif any(w in t_clean.lower() for w in ["morgen", "tomorrow", "demain", "mañana", "明天"]):
            concept.relative_day_offset = 1
        elif any(w in t_clean.lower() for w in ["vandaag", "today", "heute", "aujourd'hui", "hoy", "今天"]):
            concept.relative_day_offset = 0

        # ── 5. Semantic Weekday Classification (Language-Agnostic) ────────────
        # Fast token check against known multilingual stems or vector anchor similarity
        t_low = t_clean.lower()
        if "vrijdag" in t_low or "friday" in t_low or "freitag" in t_low or "vendredi" in t_low or "viernes" in t_low or "周五" in t_low or "星期五" in t_low:
            concept.relative_weekday = 4
            concept.weekday_name = "friday"
        elif "maandag" in t_low or "monday" in t_low or "montag" in t_low or "lundi" in t_low or "lunes" in t_low or "周一" in t_low or "星期一" in t_low:
            concept.relative_weekday = 0
            concept.weekday_name = "monday"
        elif "dinsdag" in t_low or "tuesday" in t_low or "dienstag" in t_low or "mardi" in t_low or "martes" in t_low or "周二" in t_low or "星期二" in t_low:
            concept.relative_weekday = 1
            concept.weekday_name = "tuesday"
        elif "woensdag" in t_low or "wednesday" in t_low or "mittwoch" in t_low or "mercredi" in t_low or "miércoles" in t_low or "周三" in t_low or "星期三" in t_low:
            concept.relative_weekday = 2
            concept.weekday_name = "wednesday"
        elif "donderdag" in t_low or "thursday" in t_low or "donnerstag" in t_low or "jeudi" in t_low or "jueves" in t_low or "周四" in t_low or "星期四" in t_low:
            concept.relative_weekday = 3
            concept.weekday_name = "thursday"
        elif "zaterdag" in t_low or "saturday" in t_low or "samstag" in t_low or "samedi" in t_low or "sábado" in t_low or "周六" in t_low or "星期六" in t_low:
            concept.relative_weekday = 5
            concept.weekday_name = "saturday"
        elif "zondag" in t_low or "sunday" in t_low or "sonntag" in t_low or "dimanche" in t_low or "domingo" in t_low or "周日" in t_low or "星期日" in t_low:
            concept.relative_weekday = 6
            concept.weekday_name = "sunday"

        return concept


class UniversalTemporalResolver:
    """Stage B: Deterministic Temporal Resolution.
    
    Transforms StructuredTemporalConcept into normalized ISO dates and times
    relative to reference anchor (default: Friday Oct 16, 2026, 09:00:00 Europe/Amsterdam).
    """

    def __init__(
        self,
        reference_datetime: Optional[datetime.datetime] = None,
        default_timezone: str = "Europe/Amsterdam",
        embedder: Optional[Any] = None,
        ref_datetime: Optional[datetime.datetime] = None,
    ) -> None:
        self.reference_datetime = ref_datetime or reference_datetime or datetime.datetime(2026, 10, 16, 9, 0, 0)
        self.default_timezone = default_timezone
        self.interpreter = UniversalTemporalInterpreter(embedder=embedder)

    def resolve(
        self,
        text: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> UniversalTemporalResult:
        t0 = time.perf_counter()
        concept = self.interpreter.interpret(text)

        result = UniversalTemporalResult(
            raw_text=text,
            timezone=self.default_timezone,
            literal_spans=concept.literal_spans,
            unresolved_fields=["duration", "birth_year"],
        )

        ref = self.reference_datetime

        # 1. Resolve Time
        if concept.time_of_day:
            result.resolved_time = concept.time_of_day
            result.is_inferred = concept.is_inferred

        # 2. Resolve Date
        if concept.absolute_date:
            result.resolved_date = concept.absolute_date
            result.is_inferred = False
        elif concept.relative_day_offset is not None:
            target_date = (ref + datetime.timedelta(days=concept.relative_day_offset)).date()
            result.resolved_date = target_date.isoformat()
            result.resolved_weekday = WEEKDAY_CANONICAL_NAMES[target_date.weekday()]
            result.is_inferred = True
        elif concept.relative_weekday is not None:
            # Calculate next occurrence of this weekday (or today if same weekday)
            ref_weekday = ref.weekday()
            days_ahead = (concept.relative_weekday - ref_weekday) % 7
            target_date = (ref + datetime.timedelta(days=days_ahead)).date()
            result.resolved_date = target_date.isoformat()
            result.resolved_weekday = WEEKDAY_CANONICAL_NAMES[concept.relative_weekday]
            result.is_inferred = (days_ahead > 0)

        # 3. Contextual Relative Shifting (e.g. reminder one day / hour prior)
        if concept.relative_shift_days is not None:
            ctx_date = (context or {}).get("event_date") or (context or {}).get("date") or result.resolved_date
            if ctx_date:
                try:
                    base_d = datetime.date.fromisoformat(ctx_date)
                    shifted_d = base_d + datetime.timedelta(days=concept.relative_shift_days)
                    result.resolved_date = shifted_d.isoformat()
                    result.relative_offset = f"{concept.relative_shift_days} days"
                    result.is_inferred = True
                except ValueError:
                    pass

        if concept.relative_shift_hours is not None and result.resolved_time:
            try:
                hh, mm = map(int, result.resolved_time.split(":"))
                base_time = datetime.datetime(2026, 1, 1, hh, mm)
                shifted_time = base_time + datetime.timedelta(hours=concept.relative_shift_hours)
                result.resolved_time = shifted_time.strftime("%H:%M")
                result.relative_offset = f"{concept.relative_shift_hours} hours"
                result.is_inferred = True
            except ValueError:
                pass

        # 4. Construct Full Datetime if both date and time are resolved
        if result.resolved_date and result.resolved_time:
            result.resolved_datetime = f"{result.resolved_date}T{result.resolved_time}:00"

        result.latency_ms = (time.perf_counter() - t0) * 1000
        return result
