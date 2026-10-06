"""Orchestration for external benchmark readiness and controlled modules."""

from __future__ import annotations

import copy
import uuid
from typing import Any, Dict, List, Optional

from .adapters import BENCHMARK_SPECS, adapter_catalog, create_adapter
from .arbitration import run_arbitration_experiment
from .contracts import CanonicalEpisodeTrace, ExternalSourceType, ModelConfig, state_fingerprint
from .rl_teacher import run_rl_teacher_experiment
from .self_improvement import run_self_improvement_filter_experiment
from .world_model import run_world_model_experiment


class ExternalResearchSession:
    def __init__(self, module: str, seed: int = 1) -> None:
        self.session_id = f"ext_{uuid.uuid4().hex[:10]}"
        self.module = module
        self.seed = seed
        self.trace: List[CanonicalEpisodeTrace] = []
        self.model_manifest = [ModelConfig("mock", "mock-small", ["text", "structured_output"], 1, 20, 8192), ModelConfig("mock", "mock-large", ["text", "reasoning", "tool_use"], 5, 80, 32768)]

    def state(self) -> Dict[str, Any]:
        return {"session_id": self.session_id, "module": self.module, "seed": self.seed, "trace_count": len(self.trace), "source_types": [x.value for x in ExternalSourceType], "model_manifest": [m.__dict__ for m in self.model_manifest], "trace": [x.to_dict() for x in self.trace[-20:]]}


class ExternalResearchLab:
    def __init__(self) -> None:
        self.sessions: Dict[str, ExternalResearchSession] = {}

    def benchmark_catalog(self) -> List[Dict[str, Any]]:
        return adapter_catalog()

    def create_session(self, module: str, seed: int = 1) -> ExternalResearchSession:
        session = ExternalResearchSession(module, seed)
        self.sessions[session.session_id] = session
        return session

    def get_session(self, session_id: str) -> ExternalResearchSession:
        if session_id not in self.sessions: raise KeyError(session_id)
        return self.sessions[session_id]

    def prepare_benchmark(self, slug: str) -> Dict[str, Any]:
        return create_adapter(slug).prepare()

    def external_scoreboard(self) -> List[Dict[str, Any]]:
        rows = []
        for item in self.benchmark_catalog():
            rows.append({"benchmark": item["name"], "version": item["version"], "instances": None, "agent": None, "model": None, "success": None, "cost": None, "latency": None, "status": item["status"], "blocker": "official checkout/data/harness unavailable" if item["status"] != "READY" else None})
        return rows

    def evaluate_module(self, module: str, seeds: Optional[List[int]] = None) -> Dict[str, Any]:
        if module == "world-models": return run_world_model_experiment(seeds)
        if module == "rl-teacher": return run_rl_teacher_experiment(seeds)
        if module == "self-improvement": return run_self_improvement_filter_experiment()
        if module == "model-arbitration": return run_arbitration_experiment(seeds)
        raise KeyError(module)

    def artifact_catalog(self) -> List[str]:
        return ["longmemeval", "osworld", "synthetic_hospital", "health_agent", "swe_bench", "world_models", "rl_teacher", "self_improvement", "model_arbitration", "integrated"]


EXTERNAL_RESEARCH_LAB = ExternalResearchLab()
