"""
Domain A: Electrical / Circuit Diagnosis.
Procedurally generates circuit faults, topology constraints, and multi-step diagnostic observations.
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


class CircuitDomain(BaseDomain):
    """Synthetic electrical circuit diagnosis domain."""

    STANDARD_COMPONENTS = ["R1", "R2", "SW1", "RELAY_K1", "FUSE_F1", "SENSOR_S1", "MOTOR_M1", "DIODE_D1"]
    OOD_COMPONENTS = ["Z99", "VARISTOR_VX", "RELAY_OMEGA", "ISOLATOR_ISO", "SHUNT_SH4", "GATE_G9"]

    FAULT_TYPES = [
        ("open_circuit", "open circuit / disconnected terminal"),
        ("short_to_ground", "short circuit to ground"),
        ("blown", "blown / open element"),
        ("high_resistance", "degraded high contact resistance"),
        ("stuck_open", "stuck in open position"),
        ("stuck_closed", "stuck in closed position"),
        ("sensor_zero", "sensor reading stuck at zero"),
    ]

    STATE_TEMPLATES = [
        "Circuit subsystem {comp_name} exhibits erratic voltage drops.",
        "The power delivery bus for {comp_name} reports an unexpected fault state.",
        "Diagnostic monitor alerted: abnormal operation in circuit segment containing {comp_name}.",
        "Automated diagnostic check flagged low output on branch {comp_name}.",
    ]

    EVIDENCE_TEMPLATES = {
        "voltage": [
            "Multimeter measurement at {target} reads {val}V.",
            "Voltage probe at test point {target} shows {val}V.",
            "Logic monitor records a potential of {val}V at {target}.",
        ],
        "continuity": [
            "Continuity test across {target} returns {val}.",
            "Ohm-meter inspection across {target} indicates {val} continuity.",
            "Conductance probe on {target} verifies circuit is {val}.",
        ],
        "thermal": [
            "Thermal camera inspection of {target} detects {val} heat dissipation.",
            "Infrared sensor on {target} reports {val} temperature.",
        ],
        "sensor_output": [
            "Telemetry channel for {target} outputs raw value: {val}.",
            "Diagnostic bus reports sensor {target} value is {val}.",
        ],
        "multi_hop": [
            "Chained topology inspection: downstream element {target} verifies nominal continuity across the upstream series chain ({val}).",
            "Multi-stage diagnostic probe at {target} confirms that upstream dependency cascade holds: {val}.",
        ],
    }

    CANDIDATE_TEMPLATES = [
        "{comp}: {desc}",
        "Fault in {comp} causing {desc}",
        "Hypothesis: {desc} within {comp}",
        "{desc} detected on {comp}",
    ]

    def __init__(self):
        super().__init__("circuit")

    def candidate_to_text(self, candidate: AbstractHypothesis, rng: random.Random) -> str:
        tmpl = rng.choice(self.CANDIDATE_TEMPLATES)
        comp = candidate.attributes.get("component", candidate.name)
        desc = candidate.attributes.get("fault_desc", "malfunction")
        return tmpl.format(comp=comp, desc=desc)

    def evidence_to_text(self, evidence: AbstractEvidence, rng: random.Random) -> str:
        obs_type = evidence.observation_type
        tmpls = self.EVIDENCE_TEMPLATES.get(obs_type, ["Observation at {target}: {val}."])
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
        comp_pool = self.OOD_COMPONENTS if unseen_entities else self.STANDARD_COMPONENTS
        comp_pool = list(comp_pool)
        rng.shuffle(comp_pool)

        # Select candidate components
        selected_comps = comp_pool[:min(len(comp_pool), num_candidates)]
        while len(selected_comps) < num_candidates:
            selected_comps.append(f"COMP_{len(selected_comps)+1}")

        # Create candidate hypotheses
        candidates: List[AbstractHypothesis] = []
        for i, comp in enumerate(selected_comps):
            fault_code, fault_desc = rng.choice(self.FAULT_TYPES)
            c_id = f"c_{i}_{comp}"
            candidates.append(
                AbstractHypothesis(
                    id=c_id,
                    name=comp,
                    category="circuit_fault",
                    attributes={"component": comp, "fault_code": fault_code, "fault_desc": fault_desc},
                )
            )

        # Decide ground-truth outcome
        # Outcomes: unique (1 viable), uncertain (k viable), contradiction (0 viable)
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

        # Generate multi-step evidence to eliminate eliminated_candidates across depth steps
        evidence_sequence: List[AbstractEvidence] = []
        steps_count = max(1, reasoning_depth)
        
        # Partition eliminated candidates across steps
        elim_per_step: List[List[AbstractHypothesis]] = [[] for _ in range(steps_count)]
        for idx, elim_c in enumerate(eliminated_candidates):
            step_idx = idx % steps_count
            elim_per_step[step_idx].append(elim_c)

        for step_idx in range(steps_count):
            to_eliminate = elim_per_step[step_idx]
            if unseen_rule_combos and step_idx % 2 == 1:
                obs_type = "multi_hop"
            else:
                obs_type = rng.choice(["voltage", "continuity", "thermal", "sensor_output"])
            
            if to_eliminate:
                target_comp = to_eliminate[0].attributes["component"]
                # Create an observation that rules out to_eliminate
                if obs_type == "voltage":
                    obs_val = rng.choice([5, 12, 24])
                elif obs_type == "continuity":
                    obs_val = "confirmed"
                elif obs_type == "thermal":
                    obs_val = "normal"
                else:
                    obs_val = "nominal"

                incomp_ids = {c.id for c in to_eliminate}
                ev = AbstractEvidence(
                    id=f"ev_step_{step_idx}_{target_comp}",
                    observation_type=obs_type,
                    target_entity=target_comp,
                    observed_value=obs_val,
                    incompatible_hypotheses=incomp_ids,
                    is_distractor=False,
                )
                evidence_sequence.append(ev)
            else:
                # Add a neutral observation that eliminates no one
                comp = rng.choice(selected_comps)
                ev = AbstractEvidence(
                    id=f"ev_step_{step_idx}_neutral_{comp}",
                    observation_type=obs_type,
                    target_entity=comp,
                    observed_value="nominal",
                    incompatible_hypotheses=set(),
                    is_distractor=False,
                )
                evidence_sequence.append(ev)

        # If contradiction is required, add a final conflicting observation
        if target_viable_count == 0 and len(candidates) > 0:
            all_remaining = set(candidates) - {c for ev in evidence_sequence for c_id in ev.incompatible_hypotheses for c in candidates if c.id == c_id}
            if all_remaining:
                ev_conflict = AbstractEvidence(
                    id="ev_contradiction",
                    observation_type="voltage",
                    target_entity="BUS_MAIN",
                    observed_value=0,
                    incompatible_hypotheses={c.id for c in all_remaining},
                    is_distractor=False,
                )
                evidence_sequence.append(ev_conflict)

        # Add distractor evidence items
        for d in range(num_distractors):
            distractor_comp = f"TEST_PT_{d+1}"
            evidence_sequence.append(
                AbstractEvidence(
                    id=f"ev_distractor_{d}",
                    observation_type="voltage",
                    target_entity=distractor_comp,
                    observed_value="nominal (5.0V)",
                    incompatible_hypotheses=set(),
                    is_distractor=True,
                )
            )

        # Compute trajectory states using the Symbolic Oracle
        steps = SymbolicOracle.compute_trajectory(candidates, evidence_sequence)

        # State description
        state_tmpl = rng.choice(self.STATE_TEMPLATES)
        state_comp = candidates[0].name if candidates else "BUS"
        state_text = state_tmpl.format(comp_name=state_comp)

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
