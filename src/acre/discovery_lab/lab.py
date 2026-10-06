"""Discovery Lab catalog and orchestration."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

from .contracts import DiscoveryProvenance, FailureType
from .experiments import RUNNERS


CATALOG = [
    {"slug": "unsupervised", "name": "Unsupervised Regime Discovery", "question": "Can discovered latent regimes improve investigation and adaptation?", "status": "RUNNABLE"},
    {"slug": "perception", "name": "Vision Reliability", "question": "When is model output reliable enough to support a world belief?", "status": "DEPENDENCY_CHECKED"},
    {"slug": "cs2", "name": "CS2 Tactical World", "question": "Can offline behavior regimes expose strategy shifts?", "status": "BLOCKED_MISSING_DEMO_DATA"},
    {"slug": "active-perception", "name": "Active Perception", "question": "Given uncertainty, where should ACRE look next?", "status": "RUNNABLE"},
    {"slug": "rl-teacher", "name": "RL Teacher v2", "question": "Does teaching reduce standard-environment interactions?", "status": "DEPENDENCY_CHECKED"},
    {"slug": "world-model", "name": "Learned World Model Trust v2", "question": "When may imagined rollouts replace real interaction?", "status": "DEPENDENCY_CHECKED"},
]


class DiscoveryLab:
    def catalog(self) -> List[Dict[str, Any]]:
        return [dict(item) for item in CATALOG]

    def evaluate(self, slug: str, seeds: Sequence[int] | None = None, **kwargs: Any) -> Dict[str, Any]:
        if slug not in RUNNERS:
            raise KeyError(slug)
        runner = RUNNERS[slug]
        if slug == "cs2":
            result = runner(kwargs.get("demo_path"))
        elif slug == "transfer":
            result = runner(seeds or (1, 7, 21, 42, 84), bool(kwargs.get("cs2_available")), bool(kwargs.get("rl_available")))
        else:
            result = runner(seeds or (1, 7, 21, 42, 84))
        result["provenance_legend"] = [x.value for x in DiscoveryProvenance]
        result["failure_taxonomy"] = [x.value for x in FailureType]
        result["core_modified"] = False
        return result


DISCOVERY_LAB = DiscoveryLab()
