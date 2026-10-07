"""In-memory local-first record store and synthetic digital-life generator."""

from __future__ import annotations

import random
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

from .contracts import AdaptiveRecord, RecordType


class AdaptiveRecordStore:
    def __init__(self) -> None: self._records: Dict[str, AdaptiveRecord] = {}
    def upsert(self, records: Iterable[AdaptiveRecord]) -> int:
        for record in records: self._records[record.id] = record
        return len(self._records)
    def delete(self, record_id: str) -> bool: return self._records.pop(record_id, None) is not None
    def get(self, record_id: str) -> Optional[AdaptiveRecord]: return self._records.get(record_id)
    def list(self, namespace: Optional[str] = None, source: Optional[str] = None,
             start: Optional[str] = None, end: Optional[str] = None) -> List[AdaptiveRecord]:
        rows = list(self._records.values())
        if namespace: rows = [r for r in rows if r.namespace == namespace]
        if source: rows = [r for r in rows if r.source == source]
        if start: rows = [r for r in rows if r.timestamp >= start]
        if end: rows = [r for r in rows if r.timestamp <= end]
        return sorted(rows, key=lambda r: (r.timestamp, r.id))
    def namespaces(self) -> List[str]: return sorted({r.namespace for r in self._records.values()})


REGIME_SCHEDULE = (
    (0.00, "normal_work_week"), (0.18, "deadline_period"), (0.28, "normal_work_week"),
    (0.42, "vacation"), (0.50, "new_project"), (0.66, "shifted_schedule"),
    (0.78, "reduced_activity"), (0.86, "high_volume_communication"),
)


def _regime(day: int, days: int) -> str:
    ratio = day / max(days, 1); active = REGIME_SCHEDULE[0][1]
    for threshold, label in REGIME_SCHEDULE:
        if ratio >= threshold: active = label
    return active


def generate_digital_life(days: int, seed: int = 7, events_per_day: int = 8) -> List[AdaptiveRecord]:
    """Generate unlabeled records; hidden regimes live only in evaluator metadata."""
    rng = random.Random(seed); start = datetime(2025, 1, 1, tzinfo=timezone.utc); records=[]
    base_types = [RecordType.EMAIL, RecordType.CALENDAR_EVENT, RecordType.TASK, RecordType.DOCUMENT,
                  RecordType.MESSAGE, RecordType.USER_ACTION, RecordType.SYSTEM_EVENT]
    for day in range(days):
        regime = _regime(day, days)
        volume = events_per_day * (2 if regime == "high_volume_communication" else 1)
        volume = max(2, volume // 2) if regime in {"vacation", "reduced_activity"} else volume
        hour_shift = 3 if regime == "shifted_schedule" else 0
        for index in range(volume):
            kind = rng.choice(base_types); hour = max(0, min(23, int(rng.gauss(10 + hour_shift, 3))))
            urgency = min(1.0, max(0.0, rng.random() + (0.35 if regime == "deadline_period" else 0)))
            relevant = urgency > .72 or (kind in {RecordType.CALENDAR_EVENT, RecordType.TASK} and rng.random() < .25)
            anomaly = rng.random() < .025
            amount = round(rng.lognormvariate(4.0, .5) * (12 if anomaly and kind == RecordType.EMAIL else 1), 2)
            timestamp = start + timedelta(days=day, hours=hour, minutes=rng.randrange(60))
            topic = rng.choice(["apollo", "budget", "planning", "household", "travel"])
            content = f"{kind.value.lower()} about {topic}; urgency {urgency:.2f}"
            records.append(AdaptiveRecord(
                id=f"r{day:03d}_{index:03d}", timestamp=timestamp.isoformat(), record_type=kind.value,
                source=rng.choice(["calendar", "mail", "files", "agent", "device"]), content=content,
                structured_features={"hour": hour, "weekday": day % 7, "urgency": urgency,
                                     "amount": amount, "accepted": int(relevant and rng.random() < .8),
                                     "ignored": int((not relevant) and rng.random() < .8),
                                     "daily_volume": volume},
                metadata={"topic": topic, "_eval_hidden_regime": regime,
                          "_eval_important": relevant, "_eval_anomaly": anomaly},
                namespace={RecordType.DOCUMENT: "documents", RecordType.EMAIL: "emails",
                           RecordType.TASK: "tasks"}.get(kind, "events"),
            ))
    return records


def dataset_manifest(records: List[AdaptiveRecord], days: int, seed: int) -> Dict[str, Any]:
    return {"days": days, "seed": seed, "records": len(records),
            "types": dict(Counter(r.record_type for r in records)),
            "sources": dict(Counter(r.source for r in records)),
            "hidden_labels_excluded_from_features": True}
