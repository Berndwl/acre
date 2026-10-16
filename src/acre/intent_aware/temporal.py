"""Temporal & Contextual Reasoning Engine for Intent-Aware Generative UI (Experiment 2).

Resolves literal and relative natural language expressions into ISO dates, times,
relative offsets, and recurrence rules without fabricating unspecified information.

Features:
- Configurable reference datetime, timezone, and locale (Dutch & English)
- Distinction between literal, inferred, unknown, and conflicting fields
- Strict prevention of hallucinated defaults (no silent duration, birth year, or recurrence)
- Partial date representation (e.g., month known, exact day unknown)
- Relative temporal shifts ("twee dagen ervoor", "de ochtend ervoor")
- Complex business rules ("elke eerste maandag van de maand", "laatste werkdag van oktober")
"""

from __future__ import annotations

import calendar
import datetime
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class TemporalResolution:
    raw_text: str
    resolved_date: Optional[str] = None      # ISO "YYYY-MM-DD" or partial "YYYY-MM"
    resolved_time: Optional[str] = None      # ISO "HH:MM"
    resolved_datetime: Optional[str] = None  # ISO "YYYY-MM-DDTHH:MM:SS"
    resolved_weekday: Optional[str] = None   # "monday".."sunday"
    timezone: str = "Europe/Amsterdam"
    relative_offset: Optional[str] = None    # e.g., "-2 days", "-1 day morning"
    recurrence: Optional[str] = None         # e.g., "FIRST_MONDAY_MONTHLY"
    is_partial: bool = False                 # True if exact day is unspecified
    is_inferred: bool = False                # True if resolved relative to reference date
    is_ambiguous: bool = False               # True if multiple interpretations exist
    ambiguity_candidates: List[str] = field(default_factory=list)
    literal_spans: Dict[str, Tuple[int, int]] = field(default_factory=dict)
    unresolved_fields: List[str] = field(default_factory=list)
    conflicting_fields: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "raw_text": self.raw_text,
            "resolved_date": self.resolved_date,
            "resolved_time": self.resolved_time,
            "resolved_datetime": self.resolved_datetime,
            "resolved_weekday": self.resolved_weekday,
            "timezone": self.timezone,
            "relative_offset": self.relative_offset,
            "recurrence": self.recurrence,
            "is_partial": self.is_partial,
            "is_inferred": self.is_inferred,
            "is_ambiguous": self.is_ambiguous,
            "ambiguity_candidates": self.ambiguity_candidates,
            "unresolved_fields": self.unresolved_fields,
            "conflicting_fields": self.conflicting_fields,
        }


TemporalResolutionResult = TemporalResolution


NL_WEEKDAYS = {
    "maandag": 0, "ma": 0,
    "dinsdag": 1, "di": 1,
    "woensdag": 2, "woe": 2, "wo": 2,
    "donderdag": 3, "do": 3,
    "vrijdag": 4, "vr": 4,
    "zaterdag": 5, "za": 5,
    "zondag": 6, "zo": 6,
}

EN_WEEKDAYS = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}

ALL_WEEKDAYS = {**NL_WEEKDAYS, **EN_WEEKDAYS}

WEEKDAY_NAMES_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WEEKDAY_NAMES_NL = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]

NL_MONTHS = {
    "januari": 1, "jan": 1,
    "februari": 2, "feb": 2,
    "maart": 3, "mrt": 3,
    "april": 4, "apr": 4,
    "mei": 5,
    "juni": 6, "jun": 6,
    "juli": 7, "jul": 7,
    "augustus": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "okt": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

EN_MONTHS = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

ALL_MONTHS = {**NL_MONTHS, **EN_MONTHS}


class TemporalResolver:
    """Deterministic, locale-aware temporal interpreter with explicit uncertainty tracking."""

    def __init__(
        self,
        reference_date: Optional[datetime.datetime] = None,
        reference_datetime: Optional[datetime.datetime] = None,
        default_timezone: str = "Europe/Amsterdam",
    ) -> None:
        # Default reference date: Friday Oct 16, 2026, 09:00:00 AM Europe/Amsterdam
        self.reference_date = reference_date or reference_datetime or datetime.datetime(2026, 10, 16, 9, 0, 0)
        self.default_timezone = default_timezone

    def resolve(
        self,
        text: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> TemporalResolution:
        """Resolves natural language dates/times with zero hallucinated defaults."""
        raw_lower = text.lower().strip()
        result = TemporalResolution(raw_text=text, timezone=self.default_timezone)

        # Track what is explicitly NOT given
        result.unresolved_fields = ["duration", "birth_year", "end_time"]

        # 1. Detect Timezone
        if "nederlandse tijd" in raw_lower or "cet" in raw_lower or "cest" in raw_lower:
            result.timezone = "Europe/Amsterdam"
        elif "pst" in raw_lower or "pacific" in raw_lower:
            result.timezone = "America/Los_Angeles"
        elif "est" in raw_lower or "eastern" in raw_lower:
            result.timezone = "America/New_York"
        elif "gmt" in raw_lower or "utc" in raw_lower:
            result.timezone = "UTC"

        # 2. Extract Exact Time (HH:MM or H(:MM) am/pm or "om 10")
        times_found: List[Tuple[str, Tuple[int, int]]] = []
        # Pattern 1: 13:30 or 9:15
        for m in re.finditer(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text):
            hh, mm = int(m.group(1)), int(m.group(2))
            times_found.append((f"{hh:02d}:{mm:02d}", (m.start(), m.end())))

        # Pattern 2: "om 10" or "at 10" or "10 uur" or "10am" or "8pm"
        if not times_found:
            m_hr = re.search(r"\b(?:om|at)\s+([01]?\d|2[0-3])(?:\s*(?:uur|o'?clock))?\b", raw_lower)
            if m_hr:
                hh = int(m_hr.group(1))
                times_found.append((f"{hh:02d}:00", (m_hr.start(), m_hr.end())))
            else:
                m_ampm = re.search(r"\b([1-9]|1[0-2])\s*(am|pm)\b", raw_lower)
                if m_ampm:
                    val = int(m_ampm.group(1))
                    ampm = m_ampm.group(2)
                    hh = (val % 12) + (12 if ampm == "pm" else 0)
                    times_found.append((f"{hh:02d}:00", (m_ampm.start(), m_ampm.end())))

        if len(times_found) == 1:
            result.resolved_time = times_found[0][0]
            result.literal_spans["time"] = times_found[0][1]
        elif len(times_found) > 1:
            result.is_ambiguous = True
            result.conflicting_fields.append("time")
            result.ambiguity_candidates = [t[0] for t in times_found]
            result.resolved_time = times_found[0][0]  # primary default

        # 3. Time of day expressions: "morgenochtend" (09:00), "morgenmiddag" (14:00), "morgenavond" (19:00)
        if not result.resolved_time:
            if "ochtend" in raw_lower or "morning" in raw_lower:
                result.resolved_time = "09:00"
                result.is_inferred = True
            elif "middag" in raw_lower or "afternoon" in raw_lower:
                result.resolved_time = "14:00"
                result.is_inferred = True
            elif "avond" in raw_lower or "evening" in raw_lower:
                result.resolved_time = "19:00"
                result.is_inferred = True

        # 4. Extract Date / Day / Relative Day
        ref = self.reference_date

        # Case A: Complex Business Rules
        # "elke eerste maandag van de maand"
        if "eerste maandag" in raw_lower or "first monday" in raw_lower:
            result.recurrence = "FIRST_MONDAY_MONTHLY"
            result.is_partial = True
            result.resolved_weekday = "monday"
            return result

        # "laatste werkdag van oktober" or "last business day of october"
        m_last = re.search(r"laatste werkdag van (\w+)|last business day of (\w+)", raw_lower)
        if m_last:
            mon_name = m_last.group(1) or m_last.group(2)
            mon_idx = ALL_MONTHS.get(mon_name, ref.month)
            year = ref.year if mon_idx >= ref.month else ref.year + 1
            # Compute last business day (Mon-Fri)
            num_days = calendar.monthrange(year, mon_idx)[1]
            last_date = datetime.date(year, mon_idx, num_days)
            while last_date.weekday() >= 5:  # Saturday or Sunday
                last_date -= datetime.timedelta(days=1)
            result.resolved_date = last_date.isoformat()
            result.is_inferred = True
            return result

        # Case B: Relative Shifting (Relative to Event Context or Reference Date)
        # "twee dagen ervoor", "2 days before", "de ochtend ervoor"
        m_shift = re.search(r"(?:(\d+)\s+dagen\s+ervoor|(\d+)\s+days?\s+before|de\s+ochtend\s+ervoor)", raw_lower)
        if m_shift:
            days_back = int(m_shift.group(1) or m_shift.group(2)) if (m_shift.group(1) or m_shift.group(2)) else 1
            is_morning = "ochtend" in raw_lower or "morning" in raw_lower
            result.relative_offset = f"-{days_back} days" + (" morning" if is_morning else "")

            # If context provides the event date, calculate the target reminder date!
            ctx_date_str = (context or {}).get("event_date") or (context or {}).get("date")
            if ctx_date_str:
                try:
                    base_d = datetime.date.fromisoformat(ctx_date_str)
                    target_d = base_d - datetime.timedelta(days=days_back)
                    result.resolved_date = target_d.isoformat()
                    if is_morning:
                        result.resolved_time = "09:00"
                    result.is_inferred = True
                    return result
                except ValueError:
                    pass

        # "over twee weken" or "over 2 weken" or "in 2 weeks"
        m_weeks = re.search(r"(?:over|in)\s+(\d+|twee|two)\s+we(?:ken|eks)", raw_lower)
        if m_weeks:
            num = 2 if m_weeks.group(1) in ("twee", "two") else int(m_weeks.group(1))
            target_date = (ref + datetime.timedelta(weeks=num)).date()
            result.resolved_date = target_date.isoformat()
            result.is_inferred = True
            return result

        # "volgende maand" or "next month"
        if "volgende maand" in raw_lower or "next month" in raw_lower:
            next_m = 1 if ref.month == 12 else ref.month + 1
            next_y = ref.year + 1 if ref.month == 12 else ref.year
            result.resolved_date = f"{next_y:04d}-{next_m:02d}"
            result.is_partial = True
            result.is_inferred = True
            return result

        # "vandaag" / "today"
        if "vandaag" in raw_lower or "today" in raw_lower:
            result.resolved_date = ref.date().isoformat()
            result.resolved_weekday = WEEKDAY_NAMES_EN[ref.weekday()]
            result.is_inferred = True

        # "morgen" / "tomorrow"
        elif "overmorgen" in raw_lower or "day after tomorrow" in raw_lower:
            target = (ref + datetime.timedelta(days=2)).date()
            result.resolved_date = target.isoformat()
            result.is_inferred = True
        elif "morgen" in raw_lower or "tomorrow" in raw_lower:
            target = (ref + datetime.timedelta(days=1)).date()
            result.resolved_date = target.isoformat()
            result.is_inferred = True

        # Weekdays: "vrijdag" or "volgende vrijdag" or "friday" or "next friday"
        for w_name, w_idx in ALL_WEEKDAYS.items():
            pattern = rf"\b(?:(volgende|komende|next)\s+)?({w_name})\b"
            m_w = re.search(pattern, raw_lower)
            if m_w:
                is_next = bool(m_w.group(1))
                result.resolved_weekday = WEEKDAY_NAMES_EN[w_idx]
                result.literal_spans["weekday"] = (m_w.start(2), m_w.end(2))

                # Calculate days ahead
                curr_w = ref.weekday()
                days_ahead = (w_idx - curr_w) % 7
                if days_ahead == 0 and not is_next:
                    # Same day as reference
                    target_date = ref.date()
                elif days_ahead == 0 and is_next:
                    target_date = (ref + datetime.timedelta(days=7)).date()
                else:
                    if is_next and days_ahead < 7:
                        days_ahead += 7
                    target_date = (ref + datetime.timedelta(days=days_ahead)).date()

                result.resolved_date = target_date.isoformat()
                result.is_inferred = True
                break

        # Explicit numeric date: e.g. "25 oktober" or "October 25" or "2026-10-25"
        for m_name, m_num in ALL_MONTHS.items():
            m_exp = re.search(rf"\b(\d{{1,2}})\s+{m_name}\b|\b{m_name}\s+(\d{{1,2}})\b", raw_lower)
            if m_exp:
                day_num = int(m_exp.group(1) or m_exp.group(2))
                y = ref.year if m_num >= ref.month else ref.year + 1
                try:
                    d = datetime.date(y, m_num, day_num)
                    result.resolved_date = d.isoformat()
                    result.literal_spans["date"] = (m_exp.start(), m_exp.end())
                    result.is_inferred = False
                    break
                except ValueError:
                    pass

        # Build full ISO resolved_datetime if both date and time exist
        if result.resolved_date and result.resolved_time and not result.is_partial:
            result.resolved_datetime = f"{result.resolved_date}T{result.resolved_time}:00"

        return result
