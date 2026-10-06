"""
ACRE Providers: Deterministic Provider.
Rule-based structured proposer and planner ensuring fast, reproducible execution
and reliable offline test suite execution.
"""

from __future__ import annotations
import time
from typing import Dict, List, Any, Optional

from src.acre.providers.interface import HypothesisProvider, PlannerProvider
from src.acre.providers.accounting import LLMCallAccountant


class DeterministicProvider(HypothesisProvider, PlannerProvider):
    """
    Deterministic hypothesis generator and action planner.
    Emulates an LLM proposer without requiring an active GPU server or cloud API.
    """

    def __init__(self, token_cost_multiplier: int = 120):
        self.token_cost_multiplier = token_cost_multiplier

    def propose_hypotheses(
        self,
        context: Dict[str, Any],
        accountant: Optional[LLMCallAccountant] = None,
        episode_id: str = "default",
        step: int = 0,
    ) -> List[Dict[str, Any]]:
        t0 = time.perf_counter()
        focal = context.get("focal_entities", [])
        mechanics = context.get("relevant_mechanics", [])
        proposals: List[Dict[str, Any]] = []

        # Generate candidate pairs among focal entities
        for i in range(len(focal)):
            for j in range(i + 1, min(len(focal), i + 4)):
                u, v = focal[i], focal[j]
                proposals.append({
                    "subject": u,
                    "target": v,
                    "relation": "transforms_to" if "item" in u and "item" in v else "yields",
                    "description": f"Testing if interaction with {u} produces or alters {v}",
                    "priority": "HIGH" if any(u in str(m) for m in mechanics) else "MEDIUM",
                })

        latency = (time.perf_counter() - t0) * 1000 + 1.5
        in_tokens = len(str(context)) // 4
        out_tokens = len(proposals) * 25

        if accountant:
            accountant.record_call(
                call_id=f"det_hyp_{int(time.time()*1000)}",
                episode_id=episode_id,
                step=step,
                category="HYPOTHESIS",
                reason="Propose candidates for unexplored entities",
                input_tokens=in_tokens,
                output_tokens=out_tokens,
                latency_ms=latency,
                hypotheses_returned_count=len(proposals),
                was_useful=len(proposals) > 0,
            )

        return proposals[:8]

    def create_plan(
        self,
        context: Dict[str, Any],
        goal: str,
        accountant: Optional[LLMCallAccountant] = None,
        episode_id: str = "default",
        step: int = 0,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        focal = context.get("focal_entities", [])
        mechanics = context.get("relevant_mechanics", [])

        # Construct candidate action steps
        steps: List[Dict[str, Any]] = []

        # Check if known mechanics connect to goal
        target_item = None
        for part in goal.split("_"):
            if part.startswith("item"):
                target_item = part
                break

        if target_item and mechanics:
            for m in mechanics:
                effect = m.get("effect", {})
                if target_item in effect:
                    m_when = m.get("when", {})
                    steps.append({
                        "action_type": m_when.get("action", "interact"),
                        "target": m_when.get("target", focal[0] if focal else "object_1"),
                        "parameters": {},
                    })

        # Fallback exploratory step
        if not steps and focal:
            steps.append({
                "action_type": "interact",
                "target": focal[0],
                "parameters": {},
            })

        latency = (time.perf_counter() - t0) * 1000 + 2.0
        in_tokens = len(str(context)) // 4
        out_tokens = len(steps) * 30

        plan = {
            "plan_name": f"plan_for_{goal}",
            "steps": steps,
            "rationale": f"Structured plan seeking {goal} using available focal entities",
        }

        if accountant:
            accountant.record_call(
                call_id=f"det_plan_{int(time.time()*1000)}",
                episode_id=episode_id,
                step=step,
                category="PLANNING",
                reason=f"Plan sequence toward goal {goal}",
                input_tokens=in_tokens,
                output_tokens=out_tokens,
                latency_ms=latency,
                plan_returned=plan["plan_name"],
                was_useful=len(steps) > 0,
            )

        return plan
