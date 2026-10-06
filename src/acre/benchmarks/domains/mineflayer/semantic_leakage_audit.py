"""
ACRE-MF v0.1: Semantic Leakage Auditor.
Scans all agent-visible payloads (observations, available actions, prompts, hypotheses,
skills, memory, and error messages) in ANONYMOUS and REMAPPED modes for raw Minecraft identifiers.
"""

from __future__ import annotations
import re
from typing import Dict, List, Any, Tuple, Optional

# Prohibited raw Minecraft semantic tokens in Anonymous / Remapped modes
PROHIBITED_RAW_TOKENS = [
    "oak_log",
    "oak_planks",
    "crafting_table",
    "wooden_pickaxe",
    "stone_pickaxe",
    "furnace",
    "iron_ore",
    "iron_ingot",
    "coal_ore",
    "cobblestone",
    "wood",
    "plank",
    "pickaxe",
    "ore",
]


class SemanticLeakageAuditor:
    """Automated validator ensuring zero semantic leakage across agent interfaces."""

    def __init__(self, prohibited_tokens: Optional[List[str]] = None):
        self.prohibited_tokens = prohibited_tokens or PROHIBITED_RAW_TOKENS
        self.pattern = re.compile(
            r"\b(" + "|".join(re.escape(tok) for tok in self.prohibited_tokens) + r")\b",
            re.IGNORECASE,
        )

    def scan_text(self, text: str) -> List[str]:
        if not text:
            return []
        matches = self.pattern.findall(text)
        return list(set(matches))

    def scan_object(self, obj: Any) -> List[str]:
        """Recursively inspects dictionary, list, string, or object for raw token leakage."""
        leaks = []
        if isinstance(obj, str):
            leaks.extend(self.scan_text(obj))
        elif isinstance(obj, dict):
            for k, v in obj.items():
                leaks.extend(self.scan_text(str(k)))
                leaks.extend(self.scan_object(v))
        elif isinstance(obj, (list, tuple, set)):
            for item in obj:
                leaks.extend(self.scan_object(item))
        elif hasattr(obj, "to_dict"):
            leaks.extend(self.scan_object(obj.to_dict()))
        elif hasattr(obj, "__dict__"):
            leaks.extend(self.scan_object(obj.__dict__))
        return list(set(leaks))

    def audit_payload(self, obj: Any, mode: Any, field_name: str = "payload") -> Dict[str, Any]:
        mode_val = mode.value if hasattr(mode, "value") else str(mode)
        if mode_val.upper() == "SEMANTIC":
            return {"passed": True, "leaked_token": None, "inspected_field": field_name}
        leaks = self.scan_object(obj)
        passed = len(leaks) == 0
        return {
            "passed": passed,
            "leaked_token": leaks[0] if leaks else None,
            "inspected_field": field_name,
        }

    def audit_observation(self, obs: Any, mode: Any) -> Dict[str, Any]:
        return self.audit_payload(obs, mode, field_name="observation")

    def audit_action(self, action: Any, mode: Any) -> Dict[str, Any]:
        return self.audit_payload(action, mode, field_name="action")

    def audit_episode(self, episode: Any, mode: str = "ANONYMOUS") -> Dict[str, Any]:
        """
        Audits an entire episode trace.
        If mode is SEMANTIC, leakage is permitted and expected.
        If mode is ANONYMOUS or REMAPPED, leakage is strictly prohibited.
        """
        if mode.upper() == "SEMANTIC":
            return {
                "mode": mode,
                "clean": True,
                "leaks_count": 0,
                "leaks": [],
                "note": "Semantic mode allows raw Minecraft identifiers by design.",
            }

        all_leaks = []

        # Audit timeline events
        if hasattr(episode, "timeline"):
            for event in episode.timeline:
                # Agent visible events: Observation, Action, Hypothesis, Prediction, Result
                payload = getattr(event, "payload", {})
                title = getattr(event, "title", "")
                desc = getattr(event, "description", "")
                all_leaks.extend(self.scan_object(payload))
                all_leaks.extend(self.scan_text(title))
                all_leaks.extend(self.scan_text(desc))

        # Audit epistemic snapshots
        if hasattr(episode, "epistemic_snapshots"):
            for snap in episode.epistemic_snapshots:
                all_leaks.extend(self.scan_object(snap.to_dict() if hasattr(snap, "to_dict") else snap))

        unique_leaks = list(set(all_leaks))
        is_clean = len(unique_leaks) == 0

        return {
            "mode": mode,
            "clean": is_clean,
            "leaks_count": len(unique_leaks),
            "leaks": unique_leaks,
            "status": "PASS" if is_clean else "FAIL_LEAKAGE_DETECTED",
        }
