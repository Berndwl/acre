"""External benchmark adapter registry.

This module never fabricates benchmark results. A benchmark is READY only when
its official checkout/data/harness is present and passes the adapter's safety
checks. In the current workspace the official external packages are absent,
so preparation records a reproducible BLOCKED status.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


ROOT = Path(__file__).resolve().parents[3]
EXTERNAL_ROOT = ROOT / "external" / "benchmarks"
BOOTSTRAP_ROOT = ROOT / "results" / "external_research" / "bootstrap"


BENCHMARK_SPECS: Dict[str, Dict[str, Any]] = {
    "longmemeval": {
        "name": "LongMemEval", "version": "UNRESOLVED_LOCAL", "official_repo": "https://github.com/xiaowu0162/LongMemEval",
        "data_env": "LONGMEMEVAL_ROOT", "research_subset": "official cleaned split; not present locally",
        "conditions": ["LLM_WITH_RAW_HISTORY", "LLM_WITH_STANDARD_MEMORY", "ACRE", "ACRE_EXTERNAL_TEMPORAL_MEMORY"],
    },
    "osworld": {
        "name": "OSWorld", "version": "UNRESOLVED_LOCAL", "official_repo": "https://github.com/xlang-ai/OSWorld",
        "data_env": "OSWORLD_ROOT", "research_subset": "frozen 20–40 long-horizon tasks; not present locally",
        "conditions": ["DIRECT_STRONG_MODEL", "STRONG_MODEL_NORMAL_MEMORY", "STRONG_MODEL_ACRE", "SMALL_MODEL_ACRE", "EPISTEMIC_ROUTER"],
    },
    "synthetic_hospital": {
        "name": "Synthetic Hospital", "version": "UNRESOLVED_LOCAL", "official_repo": "EXTERNAL_REPOSITORY_REQUIRED",
        "data_env": "SYNTHETIC_HOSPITAL_ROOT", "research_subset": "leakage-safe env/Harbor tasks; not present locally",
        "conditions": ["DIRECT_LLM", "ACRE", "LLM_PLUS_ACRE", "RL_BASELINE", "RL_PLUS_ACRE_TEACHER"],
    },
    "health_agent": {
        "name": "HealthAgentBench", "version": "UNRESOLVED_LOCAL", "official_repo": "EXTERNAL_REPOSITORY_REQUIRED",
        "data_env": "HEALTH_AGENT_ROOT", "research_subset": "development split only; not present locally",
        "conditions": ["DIRECT_LLM", "ACRE", "LLM_PLUS_ACRE"],
    },
    "swe_bench": {
        "name": "SWE-bench Verified", "version": "UNRESOLVED_LOCAL", "official_repo": "https://github.com/SWE-bench/SWE-bench",
        "data_env": "SWE_BENCH_ROOT", "research_subset": "frozen 50-instance subset; not present locally",
        "conditions": ["DIRECT_AGENT", "DIRECT_AGENT_RAW_MEMORY", "ACRE_SUPERVISED_AGENT", "ACRE_MODEL_ARBITRATION"],
    },
}


class ExternalBenchmarkAdapterImpl:
    benchmark = "external"
    benchmark_version = "UNRESOLVED_LOCAL"

    def __init__(self, slug: str, root: Optional[str] = None) -> None:
        self.slug = slug
        self.spec = BENCHMARK_SPECS[slug]
        configured = root or os.environ.get(self.spec["data_env"])
        candidates = [Path(configured)] if configured else []
        candidates.extend([EXTERNAL_ROOT / slug, EXTERNAL_ROOT / slug.replace("_", "-")])
        self.root = next((p for p in candidates if p.exists()), candidates[0] if candidates else None)
        self.instance_id: Optional[str] = None
        self.seed = 1
        self._terminal = False

    def _bootstrap_status(self) -> Optional[Dict[str, Any]]:
        path = BOOTSTRAP_ROOT / f"{self.slug}.json"
        if not path.exists(): return None
        try: return __import__("json").loads(path.read_text(encoding="utf-8"))
        except Exception: return {"status": "FAILED", "error": "bootstrap manifest unreadable"}

    def _validate_repo(self) -> Dict[str, Any]:
        if not self.root or not self.root.exists():
            return {"present": False, "expected_repository": False, "reason": "local root does not exist"}
        readme = self.root / "README.md"
        text = readme.read_text(encoding="utf-8", errors="ignore") if readme.exists() else ""
        name = self.spec["name"].lower().replace("-", "")
        checkout_marker = (self.root / ".git").exists() or readme.exists()
        expected = checkout_marker and (name in text.lower().replace("-", "") or self.slug in str(self.root).lower())
        reason = None if expected else "directory does not contain an official checkout marker (README.md or .git)"
        return {"present": checkout_marker, "expected_repository": expected, "reason": reason}

    def _data_present(self) -> bool:
        if not self.root or not self.root.exists(): return False
        data_dirs = [self.root / "data", self.root / "dataset", self.root / "datasets", self.root / "instances"]
        if any(p.exists() and any(p.iterdir()) for p in data_dirs): return True
        # LongMemEval data is sometimes supplied as a root-level JSON/JSONL file.
        return self.slug == "longmemeval" and any(p.suffix.lower() in {".json", ".jsonl"} and p.stat().st_size > 1024 for p in self.root.glob("*.json*"))

    def _runtime_present(self) -> bool:
        return bool(sys.executable or shutil.which("python") or shutil.which("python3"))

    def _model_ready(self) -> bool:
        return bool(os.environ.get("ACRE_EXTERNAL_MODEL") or os.environ.get("OPENAI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY"))

    def prepare(self) -> Dict[str, Any]:
        bootstrap = self._bootstrap_status(); repo = self._validate_repo(); data_present = self._data_present(); runtime_present = self._runtime_present(); model_ready = self._model_ready()
        reasons: List[str] = []
        # A failed earlier clone must not mask a repository that the user later
        # downloaded manually. Re-check the actual local root first whenever it
        # exists; the bootstrap manifest remains useful evidence, not authority
        # over the filesystem.
        if bootstrap and not repo["present"] and bootstrap.get("status") in {"BLOCKED_NETWORK", "GIT_NOT_INSTALLED", "DNS_FAILURE", "AUTH_FAILURE", "REMOTE_UNAVAILABLE", "LOCAL_PERMISSION_FAILURE"}:
            status = bootstrap["status"]; reasons.extend(bootstrap.get("reasons", []))
        elif not repo["present"]:
            status = "NOT_CONFIGURED"; reasons.extend([f"{self.spec['data_env']} is not configured", "official checkout is not present under external/benchmarks"])
        elif not repo["expected_repository"]:
            status = "INVALID_INTEGRATION"; reasons.append(repo["reason"])
        elif not data_present:
            status = "ASSETS_PRESENT"; reasons.append("official repository found, but benchmark data/assets are not present")
        elif not runtime_present:
            status = "BLOCKED_RUNTIME"; reasons.append("Python runtime not discoverable")
        elif not model_ready:
            status = "READY"; reasons.append("benchmark assets are ready; configure a reproducible model before running")
        else:
            status = "READY"
        command = f"python scripts/bootstrap_external_benchmarks.py --benchmark {self.slug}"
        version = (bootstrap or {}).get("repository_commit") or self.spec["version"]
        return {"benchmark": self.slug, "name": self.spec["name"], "status": status, "root": str(self.root) if self.root else None, "local_root": str(self.root) if self.root else None, "version": version, "data_present": data_present, "runtime_present": runtime_present, "model_ready": model_ready, "reasons": reasons, "next_action": command, "bootstrap_command": command, "official_repo": self.spec["official_repo"], "research_subset": self.spec["research_subset"], "conditions": self.spec["conditions"]}

    def reset(self, instance_id: str, seed: int = 1) -> Dict[str, Any]:
        self.instance_id = instance_id; self.seed = seed; self._terminal = False
        return {"status": "BLOCKED" if self.prepare()["status"] != "READY" else "READY", "instance_id": instance_id, "seed": seed}

    def observe(self) -> Dict[str, Any]:
        return {"status": "unavailable", "benchmark": self.slug, "ground_truth": "hidden"}

    def available_actions(self) -> List[Dict[str, Any]]:
        return []

    def execute(self, action: Dict[str, Any]) -> Dict[str, Any]:
        return {"status": "blocked", "reason": "Official benchmark adapter is not prepared", "action": action}

    def is_terminal(self) -> bool:
        return self._terminal

    def score(self) -> Dict[str, Any]:
        return {"status": "NOT_RUN", "reason": "No official benchmark episode executed"}

    def get_ground_truth_for_evaluator_only(self) -> Dict[str, Any]:
        return {"status": "withheld", "reason": "Adapter contract prevents agent access"}

    def get_metadata(self) -> Dict[str, Any]:
        return {"benchmark": self.slug, **self.spec}

    def cleanup(self) -> None:
        self._terminal = True


def adapter_catalog() -> List[Dict[str, Any]]:
    return [{"slug": slug, "name": spec["name"], "version": spec["version"], "official_repo": spec["official_repo"], "status": ExternalBenchmarkAdapterImpl(slug).prepare()["status"]} for slug, spec in BENCHMARK_SPECS.items()]


def create_adapter(slug: str, root: Optional[str] = None) -> ExternalBenchmarkAdapterImpl:
    if slug not in BENCHMARK_SPECS:
        raise KeyError(slug)
    return ExternalBenchmarkAdapterImpl(slug, root)
