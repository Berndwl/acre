"""
ACRE Benchmark Lab: Metric Registry & Tripartite Success Definitions.
Enforces strict distinction between:
    1. CAPABILITY SUCCESS (e.g. skill verified, unknown-unknown detected, drift recovered)
    2. TASK SUCCESS (e.g. goal reached, checkout executed, code deciphered)
    3. EPISODE SUCCESS (e.g. episode terminated under budget with score >= threshold)

Also ensures that unmeasured or non-applicable metrics are recorded strictly as 'N/A'.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


@dataclass
class MetricMetadata:
    """Metadata definition for a tracked benchmark metric."""
    name: str
    definition: str
    metric_type: str                        # SUCCESS, PARTIAL_PROGRESS, CAPABILITY, COST, EFFICIENCY
    range: str                              # e.g., "[0.0, 1.0]", "[0, +inf)"
    higher_is_better: bool = True
    unit: str = "fraction"                  # fraction, count, tokens, seconds, bits
    na_condition: str = "Recorded when environment does not evaluate this dimension"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "definition": self.definition,
            "type": self.metric_type,
            "range": self.range,
            "higher_is_better": self.higher_is_better,
            "unit": self.unit,
            "na_condition": self.na_condition,
        }


@dataclass
class DecomposedScore:
    """Explicit multi-dimensional score components replacing opaque composite averages."""
    task_success: bool = False
    capability_success: bool = False
    episode_success: bool = False
    goal_progress: float = 0.0              # [0.0, 1.0]
    mechanic_recovery: float | str = "N/A"  # fraction of ground truth rules discovered
    prediction_accuracy: float | str = "N/A"# accuracy on unseen state/transition forecasts
    constraint_reduction: float | str = "N/A" # reduction in valid candidate search space
    skill_reuse_count: int = 0
    unknown_unknown_recovered: bool | str = "N/A"
    concept_drift_adapted: bool | str = "N/A"
    invalid_actions_count: int = 0
    knowledge_before_timeout: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_success": self.task_success,
            "capability_success": self.capability_success,
            "episode_success": self.episode_success,
            "goal_progress": round(self.goal_progress, 3) if isinstance(self.goal_progress, float) else self.goal_progress,
            "mechanic_recovery": round(self.mechanic_recovery, 3) if isinstance(self.mechanic_recovery, float) else self.mechanic_recovery,
            "prediction_accuracy": round(self.prediction_accuracy, 3) if isinstance(self.prediction_accuracy, float) else self.prediction_accuracy,
            "constraint_reduction": round(self.constraint_reduction, 3) if isinstance(self.constraint_reduction, float) else self.constraint_reduction,
            "skill_reuse_count": self.skill_reuse_count,
            "unknown_unknown_recovered": self.unknown_unknown_recovered,
            "concept_drift_adapted": self.concept_drift_adapted,
            "invalid_actions_count": self.invalid_actions_count,
            "knowledge_before_timeout": self.knowledge_before_timeout,
        }


class BenchmarkMetricRegistry:
    """Canonical registry defining metric schemas across all benchmark domains."""

    def __init__(self):
        self._metrics: Dict[str, MetricMetadata] = {}
        self._benchmark_declarations: Dict[str, Dict[str, Any]] = {}
        self._register_default_metrics()
        self._register_benchmark_mappings()

    def _register_default_metrics(self):
        core_metrics = [
            MetricMetadata(
                name="episode_success",
                definition="Indicates whether the episode met formal completion criteria within allowed step budget.",
                metric_type="SUCCESS",
                range="{True, False}",
                higher_is_better=True,
                unit="boolean",
                na_condition="Never N/A",
            ),
            MetricMetadata(
                name="task_success",
                definition="Domain-specific physical completion of the end objective (e.g. checkout, target reached).",
                metric_type="SUCCESS",
                range="{True, False}",
                higher_is_better=True,
                unit="boolean",
                na_condition="Never N/A",
            ),
            MetricMetadata(
                name="capability_success",
                definition="Specific epistemic capability verified (e.g. skill contract transferred, latent cause found).",
                metric_type="CAPABILITY",
                range="{True, False}",
                higher_is_better=True,
                unit="boolean",
                na_condition="N/A if benchmark tests no specific epistemic capability mechanism",
            ),
            MetricMetadata(
                name="goal_progress",
                definition="Normalized proportion of the multi-step goal completed [0.0, 1.0].",
                metric_type="PARTIAL_PROGRESS",
                range="[0.0, 1.0]",
                higher_is_better=True,
                unit="fraction",
            ),
            MetricMetadata(
                name="knowledge_before_timeout",
                definition="True if the agent successfully inferred the correct ground truth before step budget exhaustion.",
                metric_type="CAPABILITY",
                range="{True, False}",
                higher_is_better=True,
                unit="boolean",
            ),
            MetricMetadata(
                name="invalid_actions_count",
                definition="Number of illegal, malformed, or precondition-violating actions attempted in the episode.",
                metric_type="COST",
                range="[0, +inf)",
                higher_is_better=False,
                unit="count",
            ),
            MetricMetadata(
                name="voi_regret",
                definition="Difference between theoretical optimal experiment VOI and agent chosen experiment VOI.",
                metric_type="EFFICIENCY",
                range="[0.0, +inf)",
                higher_is_better=False,
                unit="score",
                na_condition="N/A if oracle distribution is uncomputable",
            ),
        ]
        for m in core_metrics:
            self._metrics[m.name] = m

    def _register_benchmark_mappings(self):
        # 1. Unknown Machine
        self._benchmark_declarations["unknown_machine"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["goal_progress", "knowledge_before_timeout", "invalid_actions_count"],
            "capability_metric": "mechanic_recovery",
            "cost_metrics": ["total_tokens", "total_steps"],
        }
        # 2. Black-Box API Discovery
        self._benchmark_declarations["api_discovery"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["goal_progress", "invalid_actions_count"],
            "capability_metric": "rule_discovery_success",
            "cost_metrics": ["total_tokens", "total_steps"],
        }
        # 3. Regression Hunt
        self._benchmark_declarations["regression_hunt"] = {
            "primary_metric": "episode_success",
            "secondary_metrics": ["goal_progress", "test_executions"],
            "capability_metric": "diagnostic_accuracy",
            "cost_metrics": ["total_tokens", "total_steps"],
        }
        # 4. Incident Diagnosis Lab
        self._benchmark_declarations["incident_lab"] = {
            "primary_metric": "episode_success",
            "secondary_metrics": ["goal_progress", "investigation_steps"],
            "capability_metric": "root_cause_accuracy",
            "cost_metrics": ["total_tokens", "total_steps"],
        }
        # 5. Unknown-Unknown Challenge
        self._benchmark_declarations["unknown_unknown"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["knowledge_before_timeout"],
            "capability_metric": "unknown_unknown_recovered",
            "cost_metrics": ["total_tokens", "total_steps"],
        }
        # 6. Skill Transfer
        self._benchmark_declarations["skill_transfer"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["goal_progress", "invalid_actions_count"],
            "capability_metric": "skill_transfer_success",
            "cost_metrics": ["total_tokens", "total_steps"],
        }
        # 7. World Shift
        self._benchmark_declarations["world_shift"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["goal_progress"],
            "capability_metric": "concept_drift_adapted",
            "cost_metrics": ["total_tokens", "total_steps"],
        }
        # 8. Mastermind
        self._benchmark_declarations["mastermind"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["guesses_taken", "constraint_reduction"],
            "capability_metric": "entropy_reduction_rate",
            "cost_metrics": ["total_steps"],
        }
        # 9. Minesweeper
        self._benchmark_declarations["minesweeper"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["cells_revealed_safe", "is_dead"],
            "capability_metric": "risk_adjusted_voi",
            "cost_metrics": ["total_steps"],
        }
        # 10. Hidden Constraint
        self._benchmark_declarations["hidden_constraint"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["cells_deduced_without_probe"],
            "capability_metric": "deduction_cascade_ratio",
            "cost_metrics": ["total_steps"],
        }
        # 11. Battleship
        self._benchmark_declarations["battleship"] = {
            "primary_metric": "task_success",
            "secondary_metrics": ["hit_rate", "ships_sunk"],
            "capability_metric": "spatial_belief_entropy",
            "cost_metrics": ["total_steps"],
        }

    def get_declaration(self, benchmark_id: str) -> Dict[str, Any]:
        return self._benchmark_declarations.get(benchmark_id, {})

    def list_all_metrics(self) -> List[MetricMetadata]:
        return list(self._metrics.values())


# Global singleton metric registry
metric_registry = BenchmarkMetricRegistry()
