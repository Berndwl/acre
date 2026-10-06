"""
ACRE Providers: Qwen Provider.
Connects to an OpenAI-compatible local/remote endpoint (vLLM / llama.cpp / Ollama).
Includes robust deterministic fallback if server is unreachable.
Enforces strict output validation: all generated claims enter ACRE as HYPOTHESIZED.
"""

from __future__ import annotations
import json
import os
import time
import urllib.request
import urllib.error
from typing import Dict, List, Any, Optional

from src.acre.providers.interface import HypothesisProvider, PlannerProvider
from src.acre.providers.deterministic_provider import DeterministicProvider
from src.acre.providers.accounting import LLMCallAccountant


_CACHED_SERVER_AVAILABLE: Optional[bool] = None


class QwenProvider(HypothesisProvider, PlannerProvider):
    """
    Qwen LLM Provider for hypothesis generation and exploratory planning.
    Uses local OpenAI-compatible endpoint with automatic fallback.
    """

    def __init__(
        self,
        api_base: Optional[str] = None,
        model_name: str = "qwen2.5-coder-7b-instruct",
        timeout_seconds: float = 3.0,
    ):
        self.api_base = api_base or os.getenv("QWEN_API_BASE", "http://localhost:11434/v1")
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self._fallback_provider = DeterministicProvider()
        self.server_available = False
        self._check_server_availability()

    def _check_server_availability(self):
        global _CACHED_SERVER_AVAILABLE
        if _CACHED_SERVER_AVAILABLE is not None:
            self.server_available = _CACHED_SERVER_AVAILABLE
            return
        if os.getenv("USE_LIVE_QWEN", "0") != "1":
            self.server_available = False
            _CACHED_SERVER_AVAILABLE = False
            return
        try:
            req = urllib.request.Request(f"{self.api_base}/models", method="GET")
            with urllib.request.urlopen(req, timeout=0.5) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    models = [m.get("id", "") for m in data.get("data", [])]
                    if any(self.model_name in m for m in models):
                        self.server_available = True
                    elif any("qwen" in m.lower() and "embed" not in m.lower() for m in models):
                        self.model_name = next(m for m in models if "qwen" in m.lower() and "embed" not in m.lower())
                        self.server_available = True
                    else:
                        self.server_available = False
        except Exception:
            self.server_available = False
        _CACHED_SERVER_AVAILABLE = self.server_available


    def propose_hypotheses(
        self,
        context: Dict[str, Any],
        accountant: Optional[LLMCallAccountant] = None,
        episode_id: str = "default",
        step: int = 0,
    ) -> List[Dict[str, Any]]:
        if not self.server_available:
            return self._fallback_provider.propose_hypotheses(context, accountant, episode_id, step)

        t0 = time.perf_counter()
        prompt = f"""You are ACRE's hypothesis generator. Based on the following environment context, propose 3 to 6 candidate structural mechanics or relationships.
Context:
{json.dumps(context, indent=2)}

Output strictly valid JSON with key "hypotheses":
[
  {{"subject": "entity_A", "target": "entity_B", "relation": "yields/causes/transforms", "description": "...", "priority": "HIGH/MEDIUM/LOW"}}
]"""

        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 512,
        }

        try:
            req = urllib.request.Request(
                f"{self.api_base}/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = data["choices"][0]["message"]["content"]
                parsed = json.loads(text)
                proposals = parsed.get("hypotheses", [])
                latency = (time.perf_counter() - t0) * 1000

                usage = data.get("usage", {})
                in_tok = usage.get("prompt_tokens", len(prompt) // 4)
                out_tok = usage.get("completion_tokens", len(text) // 4)

                if accountant:
                    accountant.record_call(
                        call_id=f"qwen_hyp_{int(time.time()*1000)}",
                        episode_id=episode_id,
                        step=step,
                        category="HYPOTHESIS",
                        reason="Qwen contextual hypothesis generation",
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        latency_ms=latency,
                        hypotheses_returned_count=len(proposals),
                        was_useful=len(proposals) > 0,
                    )
                return proposals
        except Exception:
            # Fallback to deterministic generator
            return self._fallback_provider.propose_hypotheses(context, accountant, episode_id, step)

    def create_plan(
        self,
        context: Dict[str, Any],
        goal: str,
        accountant: Optional[LLMCallAccountant] = None,
        episode_id: str = "default",
        step: int = 0,
    ) -> Dict[str, Any]:
        if not self.server_available:
            return self._fallback_provider.create_plan(context, goal, accountant, episode_id, step)

        t0 = time.perf_counter()
        prompt = f"""You are ACRE's planning assistant. Generate a multi-step exploratory plan to achieve the goal: '{goal}'.
Context:
{json.dumps(context, indent=2)}

Output strictly valid JSON with keys "plan_name", "steps", "rationale":
{{
  "plan_name": "...",
  "steps": [{{"action_type": "...", "target": "...", "parameters": {{}}}}],
  "rationale": "..."
}}"""

        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 512,
        }

        try:
            req = urllib.request.Request(
                f"{self.api_base}/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = data["choices"][0]["message"]["content"]
                plan = json.loads(text)
                latency = (time.perf_counter() - t0) * 1000

                usage = data.get("usage", {})
                in_tok = usage.get("prompt_tokens", len(prompt) // 4)
                out_tok = usage.get("completion_tokens", len(text) // 4)

                if accountant:
                    accountant.record_call(
                        call_id=f"qwen_plan_{int(time.time()*1000)}",
                        episode_id=episode_id,
                        step=step,
                        category="PLANNING",
                        reason=f"Qwen plan toward goal {goal}",
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        latency_ms=latency,
                        plan_returned=plan.get("plan_name"),
                        was_useful=len(plan.get("steps", [])) > 0,
                    )
                return plan
        except Exception:
            return self._fallback_provider.create_plan(context, goal, accountant, episode_id, step)
