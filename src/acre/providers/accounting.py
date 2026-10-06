"""
ACRE Providers: LLM Call Accountant.
Instruments and tracks every LLM call, token usage, latency, and call category.
Computes LLM Reduction: 1 - (mature_episode_calls / first_episode_calls).
"""

from __future__ import annotations
import time
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


@dataclass
class LLMCallRecord:
    call_id: str
    episode_id: str
    step: int
    category: str                             # PERCEPTION, HYPOTHESIS, PLANNING, RECOVERY, EXPLANATION
    reason: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    hypotheses_returned_count: int = 0
    plan_returned: Optional[str] = None
    was_useful: bool = True
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "call_id": self.call_id,
            "episode_id": self.episode_id,
            "step": self.step,
            "category": self.category,
            "reason": self.reason,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.input_tokens + self.output_tokens,
            "latency_ms": round(self.latency_ms, 2),
            "hypotheses_returned_count": self.hypotheses_returned_count,
            "plan_returned": self.plan_returned,
            "was_useful": self.was_useful,
            "timestamp": self.timestamp,
        }


class LLMCallAccountant:
    """Tracks token consumption, latency, and call categorization across episodes."""

    def __init__(self):
        self.call_history: List[LLMCallRecord] = []
        self.calls_by_episode: Dict[str, List[LLMCallRecord]] = {}

    def record_call(
        self,
        call_id: str,
        episode_id: str,
        step: int,
        category: str,
        reason: str,
        input_tokens: int,
        output_tokens: int,
        latency_ms: float,
        hypotheses_returned_count: int = 0,
        plan_returned: Optional[str] = None,
        was_useful: bool = True,
    ) -> LLMCallRecord:
        record = LLMCallRecord(
            call_id=call_id,
            episode_id=episode_id,
            step=step,
            category=category,
            reason=reason,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            hypotheses_returned_count=hypotheses_returned_count,
            plan_returned=plan_returned,
            was_useful=was_useful,
        )
        self.call_history.append(record)
        self.calls_by_episode.setdefault(episode_id, []).append(record)
        return record

    def get_episode_metrics(self, episode_id: str) -> Dict[str, Any]:
        calls = self.calls_by_episode.get(episode_id, [])
        total_in = sum(c.input_tokens for c in calls)
        total_out = sum(c.output_tokens for c in calls)
        total_latency = sum(c.latency_ms for c in calls)

        by_cat: Dict[str, int] = {}
        for c in calls:
            by_cat[c.category] = by_cat.get(c.category, 0) + 1

        return {
            "episode_id": episode_id,
            "total_calls": len(calls),
            "input_tokens": total_in,
            "output_tokens": total_out,
            "total_tokens": total_in + total_out,
            "total_latency_ms": round(total_latency, 2),
            "calls_by_category": by_cat,
        }

    def compute_reduction(self, first_episode_id: str, mature_episode_id: str) -> Dict[str, Any]:
        first_calls = len(self.calls_by_episode.get(first_episode_id, []))
        mature_calls = len(self.calls_by_episode.get(mature_episode_id, []))

        if first_calls == 0:
            reduction = 0.0
        else:
            reduction = round(1.0 - (mature_calls / first_calls), 3)

        return {
            "first_episode_calls": first_calls,
            "mature_episode_calls": mature_calls,
            "reduction_ratio": reduction,
            "reduction_percentage": f"{round(reduction * 100, 1)}%",
        }

    def get_all_records(self) -> List[Dict[str, Any]]:
        return [c.to_dict() for c in self.call_history]

    def clear(self):
        self.call_history.clear()
        self.calls_by_episode.clear()
