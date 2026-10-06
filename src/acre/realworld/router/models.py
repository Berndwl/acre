"""
ACRE-RW v0.3: Adaptive Investigation Routing Models.
Defines routes (FAST, MEDIUM, SLOW), operating modes (QUALITY, BALANCED, ECONOMY),
route decisions, escalation events, and routing mistake taxonomy.
"""

from __future__ import annotations
import uuid
import time
from enum import Enum
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


class InvestigationRoute(str, Enum):
    FAST = "FAST"        # Tool-using coding agent / validated reusable skill
    MEDIUM = "MEDIUM"    # Lightweight investigation (small hypothesis set, myopic VOI, no broad expansions)
    SLOW = "SLOW"        # Full ACRE-RW (ensemble, predictive world model, unknown-unknown monitor, lookahead VOI)


class OperatingMode(str, Enum):
    QUALITY = "QUALITY"    # Optimizes primarily for resolution rate (favors SLOW on any doubt)
    BALANCED = "BALANCED"  # Optimizes the Pareto frontier between resolution and tokens (default)
    ECONOMY = "ECONOMY"    # Optimizes resolution per million tokens (favors FAST/MEDIUM unless verified hard)


class RouteMistakeClass(str, Enum):
    NONE = "NONE"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"  # Selected FAST or MEDIUM when SLOW was required to resolve
    OVER_INVESTIGATION = "OVER_INVESTIGATION"    # Selected SLOW when task was easily resolvable via FAST/MEDIUM


@dataclass
class RouteDecision:
    """Explicit, inspectable decision emitted by the InvestigationRouter."""
    task_id: str
    route: InvestigationRoute
    mode: OperatingMode = OperatingMode.BALANCED
    confidence: float = 0.50
    reasons: List[str] = field(default_factory=list)
    features: Dict[str, Any] = field(default_factory=dict)
    expected_investigation_value: float = 0.0
    skill_matched: Optional[str] = None
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "route": self.route.value,
            "mode": self.mode.value,
            "confidence": round(self.confidence, 3),
            "reasons": self.reasons,
            "features": self.features,
            "expected_investigation_value": round(self.expected_investigation_value, 3),
            "skill_matched": self.skill_matched,
            "timestamp": self.timestamp,
        }


@dataclass
class EscalationEvent:
    """First-class event emitted when an ongoing investigation escalates to a deeper path."""
    id: str = field(default_factory=lambda: f"esc_{uuid.uuid4().hex[:8]}")
    task_id: str = ""
    from_route: InvestigationRoute = InvestigationRoute.FAST
    to_route: InvestigationRoute = InvestigationRoute.MEDIUM
    reason: str = ""
    trigger_step: int = 0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "from_route": self.from_route.value,
            "to_route": self.to_route.value,
            "reason": self.reason,
            "trigger_step": self.trigger_step,
            "timestamp": self.timestamp,
        }


@dataclass
class DeescalationEvent:
    """First-class event emitted when an ongoing SLOW investigation finishes early due to decisive localization."""
    id: str = field(default_factory=lambda: f"deesc_{uuid.uuid4().hex[:8]}")
    task_id: str = ""
    from_route: InvestigationRoute = InvestigationRoute.SLOW
    to_route: InvestigationRoute = InvestigationRoute.MEDIUM
    reason: str = ""
    trigger_step: int = 0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "from_route": self.from_route.value,
            "to_route": self.to_route.value,
            "reason": self.reason,
            "trigger_step": self.trigger_step,
            "timestamp": self.timestamp,
        }
