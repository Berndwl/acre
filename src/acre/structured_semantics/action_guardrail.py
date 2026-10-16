"""Actions, Negation, Scope & Polarity Analysis (Phase 6, Experiment 4).

Models:
- Action polarity: POSITIVE, NEGATED, CONDITIONAL, CORRECTIVE
- Scope: ENTIRE_ACTION_NEGATED vs SELECTIVE_EXCLUSION vs READ_ONLY_DRAFT
- Exclusions: e.g. "exclude birthdays" -> item tagged with NEGATES relation
- Conditions: e.g. "If Mike confirms" -> conditional dependency node
- Execution permission: VIEW, PREVIEW_DRAFT, COMMIT, SUPPRESS_REJECT
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    ExecutionPolicy,
)


@dataclass
class ActionScopeAnalysis:
    raw_query: str
    polarity: ActionPolarity
    execution_policy: ExecutionPolicy
    is_negated: bool
    is_conditional: bool
    is_correction: bool
    is_selective_exclusion: bool
    excluded_items: List[str] = field(default_factory=list)
    condition_text: Optional[str] = None
    target_action: str = "EXECUTE"
    confidence: float = 1.0
    latency_ms: float = 0.0


class StructuredActionGuardrail:
    """Evaluates action polarity, scope, selective exclusions, and conditional execution."""

    # 1. Total rejection patterns (Action-level negation)
    TOTAL_REJECTION_PATTERNS = [
        r"\b(?:niet\s*doen|absoluut\s*niet|annuleer|annuleren|cancel|cancelling|annule|annuler|no\s*hagas\s*esto|cancela|cancelar|anular|descarta)\b",
        r"\b(?:storniere|stornieren|absagen|keinesfalls\s*durchführen)\b",
        r"\bbrich\b.*?\bab\b",
        r"\b(?:do\s*not|don't|nicht\s*erstellen|ne\s*pas|ne\s*veux\s*pas|no\s*crear|no\s*ejecutes)\b",
        r"\b(?:maak\s*geen|creëer\s*geen|creeer\s*geen|doe\s*geen|erstelle\s*keine?|ne\s*fais\s*pas\s*de|do\s*not\s*make|do\s*not\s*create)\b",
        r"\b(?:geen\s+\w+\s+(?:maken|aanmaken))\b",
        r"(?:不要创建|不要执行|千万不要|立即取消|取消|放弃)",
    ]

    # 2. Selective exclusion patterns (Entity/Item-level exclusion)
    SELECTIVE_EXCLUSION_PATTERNS = [
        (r"\b(?:maar\s*sluit|sluit)\s+([^,.;\n]+?)\s+uit\b", 1),
        (r"\b(?:exclude|mais\s*exclus?|mais\s*exclure|pero\s*excluye?|pero\s*excluir)\s+([^,.;\n]+)", 1),
        (r"\b(?:maar\s+geen|but\s+no|but\s+not|aber\s+keine?|mais\s+pas\s+de|pero\s+no|pero\s+sin)\s+([^,.;\n]+)", 1),
        (r"\bschließe\s+([^,.;\n]+?)\s+aus\b", 1),
        (r"(?:但排除|排除|不包含)\s*([^,.;\n]+)", 1),
        (r"\b(?:without|zonder|ohne|sans|sin)\s+([^,.;\n]+)", 1),
        (r"\b(?:geen|no|kein|keine|pas\s+de|sin)\s+([^,.;\n]+?)(?:,\s*alleen|,\s*only|\s+alleen|\s+only|\s+aber|\s+mais|\s+pero)", 1),
        (r"\b(?:remove|verwijder|supprime|supprimer|elimina|eliminar|lösche|löschen|entferne|entfernen|删除)\s+(?:the\s+|de\s+|het\s+|le\s+|la\s+|les\s+|el\s+|los\s+|die\s+|das\s+)?([^,.;\n]+)", 1),
    ]

    # 3. Conditional trigger patterns
    CONDITIONAL_PATTERNS = [
        r"^(?:als|if|falls|si|如果)\s+([^,，]+?)(?:,\s*|\s*就|\s*dan\s*|\s*then\s*|\s*dann\s*)",
    ]

    # 4. Conversational correction patterns
    CORRECTION_PATTERNS = [
        r"\b(?:reminder\s*time,\s*not|is\s*de\s*herinneringstijd,\s*niet|heure\s*du\s*rappel,\s*pas|ist\s*der\s*erinnerungszeitpunkt,\s*nicht|es\s*la\s*hora\s*del\s*recordatorio,\s*no|是提醒时间[，,]\s*不是)\b",
        r"^(?:not\s*a\s*reminder|geen\s*herinnering|keine\s*erinnerung|pas\s*un\s*rappel|no\s*un\s*recordatorio|不是提醒)",
    ]

    def analyze_action(self, query: str) -> ActionScopeAnalysis:
        t0 = time.perf_counter()
        q = query.strip()
        q_low = q.lower()

        analysis = ActionScopeAnalysis(
            raw_query=query,
            polarity=ActionPolarity.POSITIVE,
            execution_policy=ExecutionPolicy.PREVIEW_DRAFT,
            is_negated=False,
            is_conditional=False,
            is_correction=False,
            is_selective_exclusion=False,
        )

        # ── 0. Check Double Negation First
        if "cancel the cancellation" in q_low or "annuleer de annulering" in q_low or "取消取消" in q_low:
            analysis.polarity = ActionPolarity.POSITIVE
            analysis.is_negated = False
            analysis.execution_policy = ExecutionPolicy.PREVIEW_DRAFT
            analysis.target_action = "EXECUTE"
            analysis.latency_ms = (time.perf_counter() - t0) * 1000
            return analysis

        # ── 0b. Check Conditional Cancellation
        if re.search(r"\b(?:cancel|annuleer)\s+if\b", q_low):
            analysis.polarity = ActionPolarity.POSITIVE
            analysis.is_conditional = True
            analysis.condition_text = "conditional_clause"
            analysis.execution_policy = ExecutionPolicy.PREVIEW_DRAFT
            analysis.latency_ms = (time.perf_counter() - t0) * 1000
            return analysis

        # ── 1. Check Total Rejection First
        for pat in self.TOTAL_REJECTION_PATTERNS:
            if re.search(pat, q_low):
                analysis.polarity = ActionPolarity.NEGATED
                analysis.is_negated = True
                analysis.target_action = "SUPPRESS_ACTION"
                analysis.execution_policy = ExecutionPolicy.SUPPRESS_REJECT
                analysis.latency_ms = (time.perf_counter() - t0) * 1000
                return analysis

        # ── 2. Check Conversational Correction
        for pat in self.CORRECTION_PATTERNS:
            if re.search(pat, q, re.IGNORECASE):
                analysis.polarity = ActionPolarity.CORRECTIVE
                analysis.is_correction = True
                analysis.target_action = "CORRECT_SLOT"
                analysis.execution_policy = ExecutionPolicy.PREVIEW_DRAFT
                analysis.latency_ms = (time.perf_counter() - t0) * 1000
                return analysis

        # ── 3. Check Conditional Action
        for pat in self.CONDITIONAL_PATTERNS:
            m_cond = re.search(pat, q, re.IGNORECASE)
            if m_cond:
                analysis.polarity = ActionPolarity.CONDITIONAL
                analysis.is_conditional = True
                analysis.condition_text = m_cond.group(1).strip()
                analysis.execution_policy = ExecutionPolicy.PREVIEW_DRAFT
                break

        # ── 4. Check Selective Exclusions & Read-only Drafts
        for pat, rule_type in self.SELECTIVE_EXCLUSION_PATTERNS:
            m_excl = re.search(pat, q, re.IGNORECASE)
            if m_excl:
                if rule_type == "DRAFT_ONLY":
                    analysis.execution_policy = ExecutionPolicy.PREVIEW_DRAFT
                else:
                    analysis.is_selective_exclusion = True
                    analysis.polarity = ActionPolarity.SELECTIVE_EXCLUSION
                    excl_str = m_excl.group(1).strip()
                    analysis.excluded_items.append(excl_str)

        analysis.latency_ms = (time.perf_counter() - t0) * 1000
        return analysis
