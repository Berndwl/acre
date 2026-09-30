"""
Domain D: Data Pipeline / Data Quality Diagnosis.
Procedurally generates ETL/ELT pipeline graphs, data quality faults, and multi-step validation checks.
"""

from __future__ import annotations
import random
from typing import List, Dict, Any, Set
from .base import BaseDomain
from ..logic_engine import (
    AbstractHypothesis,
    AbstractEvidence,
    TrajectoryRecord,
    SymbolicOracle,
)


class PipelineDomain(BaseDomain):
    """Synthetic data pipeline and data quality diagnosis domain."""

    STANDARD_STAGES = [
        "kafka_ingress_events",
        "spark_bronze_cleaning",
        "dimension_enrich_join",
        "window_aggregate_hourly",
        "snowflake_silver_table",
        "dbt_gold_mart",
        "clickhouse_serving",
        "iceberg_data_lake",
    ]
    OOD_STAGES = [
        "flink_streaming_sink",
        "vector_embedding_indexer",
        "delta_change_feed",
        "cdc_debezium_connector",
        "duckdb_analytics_node",
    ]

    FAULT_TYPES = [
        ("dropped_rows", "filter predicate dropping 35% of valid records"),
        ("duplicate_records", "missing deduplication key producing duplicate primary keys"),
        ("timezone_skew", "UTC vs local time offset mismatch corrupting partition date"),
        ("stale_watermark", "event-time watermark halted causing dropped late data"),
        ("join_null_explosion", "null join keys causing Cartesian product in stage"),
        ("schema_coercion", "silent cast of string UUID to null on schema change"),
        ("unvalidated_nulls", "upstream schema drift injecting nulls into non-nullable column"),
    ]

    STATE_TEMPLATES = [
        "Data quality monitor: row anomaly detected downstream of pipeline stage {stage}.",
        "Warehouse integrity alarm: reconciliation metric failed for dataset fed by {stage}.",
        "DataOps incident: financial reporting mart discrepancies traced to ETL segment {stage}.",
        "Automated assertion failure in dbt test suite on tables populated by {stage}.",
    ]

    EVIDENCE_TEMPLATES = {
        "row_count": [
            "Row count audit at stage {target} indicates: {val}.",
            "Volume difference monitor for {target} recorded: {val}.",
        ],
        "validation_check": [
            "Great Expectations validation suite on {target} reports: {val}.",
            "dbt test execution for table {target} returned: {val}.",
        ],
        "schema_audit": [
            "Schema enforcement check on {target} confirms: {val}.",
            "Avro schema registry compatibility check for {target} shows: {val}.",
        ],
        "watermark_lag": [
            "Watermark lag metric on streaming node {target} is {val}.",
            "Consumer group offset lag for {target} reads {val}.",
        ],
    }

    CANDIDATE_TEMPLATES = [
        "Pipeline defect at {stage}: {desc}",
        "{stage} anomaly: {desc}",
        "Hypothesis: {desc} in stage {stage}",
        "Fault isolated to {stage} caused by {desc}",
    ]

    def __init__(self):
        super().__init__("pipeline")

    def candidate_to_text(self, candidate: AbstractHypothesis, rng: random.Random) -> str:
        tmpl = rng.choice(self.CANDIDATE_TEMPLATES)
        stage = candidate.attributes.get("stage", candidate.name)
        desc = candidate.attributes.get("fault_desc", "pipeline data error")
        return tmpl.format(stage=stage, desc=desc)

    def evidence_to_text(self, evidence: AbstractEvidence, rng: random.Random) -> str:
        obs_type = evidence.observation_type
        tmpls = self.EVIDENCE_TEMPLATES.get(obs_type, ["Audit check for {target}: {val}."])
        tmpl = rng.choice(tmpls)
        return tmpl.format(target=evidence.target_entity, val=evidence.observed_value)

    def generate_problem(
        self,
        rng: random.Random,
        problem_id: str,
        num_candidates: int = 6,
        reasoning_depth: int = 3,
        num_distractors: int = 1,
        allow_contradiction: bool = False,
        allow_uncertainty: bool = True,
        unseen_entities: bool = False,
        unseen_rule_combos: bool = False,
    ) -> TrajectoryRecord:
        stage_pool = self.OOD_STAGES if unseen_entities else self.STANDARD_STAGES
        stage_pool = list(stage_pool)
        rng.shuffle(stage_pool)

        selected_stages = stage_pool[:min(len(stage_pool), num_candidates)]
        while len(selected_stages) < num_candidates:
            selected_stages.append(f"stage_{len(selected_stages)+1}")

        candidates: List[AbstractHypothesis] = []
        for i, stage in enumerate(selected_stages):
            fault_code, fault_desc = rng.choice(self.FAULT_TYPES)
            c_id = f"pipeline_{i}_{stage}"
            candidates.append(
                AbstractHypothesis(
                    id=c_id,
                    name=stage,
                    category="pipeline_fault",
                    attributes={"stage": stage, "fault_code": fault_code, "fault_desc": fault_desc},
                )
            )

        if allow_contradiction and rng.random() < 0.15:
            target_viable_count = 0
        elif allow_uncertainty and rng.random() < 0.35:
            target_viable_count = rng.randint(2, min(3, len(candidates)))
        else:
            target_viable_count = 1

        viable_candidates = set(rng.sample(candidates, k=max(1, target_viable_count)))
        if target_viable_count == 0:
            viable_candidates = set()

        eliminated_candidates = [c for c in candidates if c not in viable_candidates]
        rng.shuffle(eliminated_candidates)

        evidence_sequence: List[AbstractEvidence] = []
        steps_count = max(1, reasoning_depth)
        elim_per_step: List[List[AbstractHypothesis]] = [[] for _ in range(steps_count)]
        for idx, elim_c in enumerate(eliminated_candidates):
            step_idx = idx % steps_count
            elim_per_step[step_idx].append(elim_c)

        for step_idx in range(steps_count):
            to_eliminate = elim_per_step[step_idx]
            obs_type = rng.choice(["row_count", "validation_check", "schema_audit", "watermark_lag"])

            if to_eliminate:
                target_stage = to_eliminate[0].attributes["stage"]
                incomp_ids = {c.id for c in to_eliminate}
                obs_val = "100% matched, zero discrepancies detected"

                ev = AbstractEvidence(
                    id=f"ev_step_{step_idx}_{target_stage}",
                    observation_type=obs_type,
                    target_entity=target_stage,
                    observed_value=obs_val,
                    incompatible_hypotheses=incomp_ids,
                    is_distractor=False,
                )
                evidence_sequence.append(ev)
            else:
                stage = rng.choice(selected_stages)
                ev = AbstractEvidence(
                    id=f"ev_step_{step_idx}_neutral_{stage}",
                    observation_type=obs_type,
                    target_entity=stage,
                    observed_value="nominal throughput",
                    incompatible_hypotheses=set(),
                    is_distractor=False,
                )
                evidence_sequence.append(ev)

        if target_viable_count == 0 and len(candidates) > 0:
            all_remaining = set(candidates) - {c for ev in evidence_sequence for c_id in ev.incompatible_hypotheses for c in candidates if c.id == c_id}
            if all_remaining:
                ev_conflict = AbstractEvidence(
                    id="ev_contradiction_pipeline",
                    observation_type="validation_check",
                    target_entity="global_warehouse_root",
                    observed_value="FATAL: Complete database offline due to external cloud outage",
                    incompatible_hypotheses={c.id for c in all_remaining},
                    is_distractor=False,
                )
                evidence_sequence.append(ev_conflict)

        for d in range(num_distractors):
            evidence_sequence.append(
                AbstractEvidence(
                    id=f"ev_distractor_{d}",
                    observation_type="row_count",
                    target_entity=f"staging_scratch_table_{d+1}",
                    observed_value="healthy",
                    incompatible_hypotheses=set(),
                    is_distractor=True,
                )
            )

        steps = SymbolicOracle.compute_trajectory(candidates, evidence_sequence)

        state_tmpl = rng.choice(self.STATE_TEMPLATES)
        state_stage = candidates[0].name if candidates else "main_pipeline"
        state_text = state_tmpl.format(stage=state_stage)

        return TrajectoryRecord(
            domain=self.name,
            problem_id=problem_id,
            state_description=state_text,
            all_candidates=candidates,
            all_evidence=evidence_sequence,
            steps=steps,
            metadata={
                "reasoning_depth": reasoning_depth,
                "unseen_entities": unseen_entities,
                "target_viable_count": target_viable_count,
            },
        )
