"""
ACRE-RW v0.3: Route Scorer & Expected Investigation Value.
Provides an extensible RouteScorer interface (compatible with future CLM contrastive rankers)
and an interpretable structured signal extractor.
"""

from __future__ import annotations
import re
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional

from src.acre.realworld.router.models import (
    InvestigationRoute,
    OperatingMode,
    RouteDecision,
)
from src.acre.realworld.skills.contract import SkillContract, SkillStatus
from src.acre.realworld.memory.consolidation import ConsolidatedMemoryStore


class RouteScorer(ABC):
    """Abstract interface for scoring candidate routes or diagnostic actions."""

    @abstractmethod
    def score_task(
        self,
        task_id: str,
        issue_description: str,
        failing_test: Optional[str] = None,
        context_files: Optional[List[str]] = None,
        memory: Optional[ConsolidatedMemoryStore] = None,
        available_skills: Optional[List[SkillContract]] = None,
        mode: OperatingMode = OperatingMode.BALANCED,
    ) -> RouteDecision:
        """Evaluates signals and returns an inspectable RouteDecision."""
        pass


class StructuredFeatureRouteScorer(RouteScorer):
    """
    Interpretable linear/rule feature scorer using cheap, transparent signals.
    Does NOT require calling an expensive LLM simply to decide whether to use an LLM.
    """

    def score_task(
        self,
        task_id: str,
        issue_description: str,
        failing_test: Optional[str] = None,
        context_files: Optional[List[str]] = None,
        memory: Optional[ConsolidatedMemoryStore] = None,
        available_skills: Optional[List[SkillContract]] = None,
        mode: OperatingMode = OperatingMode.BALANCED,
    ) -> RouteDecision:
        reasons: List[str] = []
        features: Dict[str, Any] = {}

        issue_lower = issue_description.lower()
        context_files = context_files or []

        # 1. Skill Matching Signal (Cheapest path)
        matched_skill = None
        if available_skills:
            for s in available_skills:
                if s.status in (SkillStatus.VALIDATED, SkillStatus.REUSABLE):
                    # Check if skill goal matches issue pattern
                    words = [w for w in s.goal.lower().split() if len(w) > 3]
                    if any(w in issue_lower for w in words):
                        matched_skill = s.id
                        reasons.append(f"Validated reusable skill '{s.name}' applies directly.")
                        break
        features["skill_matched"] = matched_skill is not None

        # 2. Issue Ambiguity & Direct Localization Signals
        has_file_path = bool(re.search(r"[\w/\\]+\.(?:py|ts|js|cs|go|java)", issue_description))
        has_symbol = bool(re.search(r"\b[A-Z][a-zA-Z0-9_]+\.[a-zA-Z0-9_]+\b", issue_description))
        is_short = len(issue_description.split()) < 12
        features["has_direct_file_path"] = has_file_path
        features["has_direct_symbol"] = has_symbol
        features["is_short"] = is_short

        # 3. Bug Family Complexity Signals
        complex_keywords = [
            "race", "deadlock", "concurrent", "leak", "starvation",
            "cross-tenant", "tenant_id", "corruption", "unhandled rejection",
            "concurrency", "distributed", "stale", "lifecycle"
        ]
        is_complex_domain = any(k in issue_lower for k in complex_keywords)
        features["is_complex_domain"] = is_complex_domain

        # 4. Failing Test Availability
        has_test = bool(failing_test)
        features["has_failing_test"] = has_test

        # 5. Dependency Spread
        cand_count = len(context_files)
        features["candidate_file_count"] = cand_count

        # Compute Expected Value of More Investigation (EVMI)
        # Low EVMI when task is already localized or matched by skill
        # High EVMI when domain is complex and files are ambiguous
        evmi = 0.0
        if is_complex_domain:
            evmi += 0.45
            reasons.append("Complex stateful or concurrency domain detected.")
        if not has_file_path and not has_symbol:
            evmi += 0.30
            reasons.append("Issue description lacks direct file or symbol references.")
        if cand_count > 3:
            evmi += 0.25
            reasons.append(f"Static retrieval returned {cand_count} competing files.")
        if matched_skill:
            evmi -= 0.50
            reasons.append("Prior validated procedural skill screens off investigation.")
        if has_file_path and has_symbol and not is_complex_domain:
            evmi -= 0.35
            reasons.append("Symptom directly identifies target symbol and file.")

        features["evmi_score"] = round(evmi, 3)

        # Route Selection based on EVMI and OperatingMode
        # Thresholds tuned conservatively per mode
        if mode == OperatingMode.QUALITY:
            fast_threshold = -0.10
            slow_threshold = 0.30
        elif mode == OperatingMode.ECONOMY:
            fast_threshold = 0.20
            slow_threshold = 0.65
        else: # BALANCED
            fast_threshold = 0.05
            slow_threshold = 0.45

        if evmi >= slow_threshold:
            selected_route = InvestigationRoute.SLOW
            conf = min(0.95, 0.60 + (evmi - slow_threshold))
        elif evmi <= fast_threshold:
            selected_route = InvestigationRoute.FAST
            conf = min(0.95, 0.60 + (fast_threshold - evmi))
        else:
            selected_route = InvestigationRoute.MEDIUM
            conf = 0.70
            reasons.append("Moderate uncertainty: static analysis and myopic investigation sufficient.")

        return RouteDecision(
            task_id=task_id,
            route=selected_route,
            mode=mode,
            confidence=conf,
            reasons=reasons,
            features=features,
            expected_investigation_value=evmi,
            skill_matched=matched_skill,
        )
