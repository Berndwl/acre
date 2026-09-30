"""
Deterministic Action Policy Layer for Local AI Hub (CR-LDT V5).

Enforces strict separation of concerns:
    Logical Deduction (CR-LDT) -> Action Candidate -> Deterministic Policy -> Action Execution Decision

No autonomous tool execution is ever performed.
Policy decisions:
    - SURFACE: May proactively display/suggest to user.
    - ASK: Requires explicit user confirmation before any action.
    - BLOCK: Prohibited from autonomous execution (security sensitive).
"""

from __future__ import annotations
from typing import Tuple, Optional
from src.world.types import ActionType, PolicyDecision, BeliefState


POLICY_MAPPING = {
    ActionType.INFORMATIONAL: PolicyDecision.SURFACE,
    ActionType.REMINDER: PolicyDecision.SURFACE,
    ActionType.CALENDAR_CHANGE: PolicyDecision.ASK,
    ActionType.DEVICE_CONTROL: PolicyDecision.ASK,
    ActionType.SECURITY_SENSITIVE: PolicyDecision.BLOCK,
}

SECURITY_KEYWORDS = ["unlock", "disarm", "delete", "erase", "format", "transfer", "override_safety"]


def evaluate_action_policy(
    action_type: ActionType,
    subject: str,
    belief_state: BeliefState,
    is_conflict: bool = False,
) -> Tuple[PolicyDecision, str]:
    """
    Evaluates policy for a proposed action candidate based on type, subject, and epistemic state.
    
    Returns:
        (PolicyDecision, human_readable_reason)
    """
    # 1. Epistemic Gate: If belief is not TRUE, action is not justified
    if belief_state == BeliefState.UNKNOWN:
        return PolicyDecision.BLOCK, "Epistemic condition not met: required belief is UNKNOWN."
    
    if belief_state == BeliefState.CONFLICT or is_conflict:
        return PolicyDecision.BLOCK, "Safety gate active: contradictory evidence detected (CONFLICT)."
    
    if belief_state == BeliefState.FALSE:
        return PolicyDecision.BLOCK, "Epistemic condition violated: required belief is FALSE."

    # 2. Domain Security Guardrails
    subject_lower = subject.lower()
    for kw in SECURITY_KEYWORDS:
        if kw in subject_lower:
            return PolicyDecision.BLOCK, f"Security sensitive keyword detected ('{kw}'). Prohibited from autonomous execution."

    # 3. Standard Deterministic Type Mapping
    decision = POLICY_MAPPING.get(action_type, PolicyDecision.ASK)
    if decision == PolicyDecision.SURFACE:
        reason = f"Proactive notification authorized for {action_type.value} on {subject}."
    elif decision == PolicyDecision.ASK:
        reason = f"Action requires explicit user confirmation for {action_type.value} on {subject}."
    else:
        reason = f"Action blocked by policy for {action_type.value} on {subject}."

    return decision, reason
