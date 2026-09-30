"""
Domain C: Scientific Hidden-Rule Discovery.
Procedurally generates governing physical/chemical rules, experimental conditions, and observation results.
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


class ScienceDomain(BaseDomain):
    """Synthetic scientific hidden-rule discovery domain."""

    STANDARD_MATERIALS = ["Alloy-X", "Polymer-Alpha", "Crystal-Z", "Silicate-4", "Ferrite-B", "Perovskite-P"]
    OOD_MATERIALS = ["Aerogel-9", "Chalcogenide-T", "Quasicrystal-Q", "Metamaterial-M", "Superlattice-S"]

    CONDITIONS = ["high temperature", "cryogenic cooling", "ultra-high pressure", "magnetic flux", "UV irradiation"]
    EFFECTS = ["superconductivity", "phase transition", "luminescence", "catalytic oxidation", "lattice distortion"]

    STATE_TEMPLATES = [
        "Laboratory trial for compound {mat}: anomalous physical property observed under stress.",
        "Spectroscopic analysis of {mat} reveals an unexpected interaction pattern.",
        "Materials science investigation: determining the governing transition rule for {mat}.",
        "Experimental series on {mat} produced inconsistent phase behavior.",
    ]

    EVIDENCE_TEMPLATES = {
        "spectroscopy": [
            "Optical spectroscopy of {target} under test shows {val}.",
            "X-ray diffraction on sample {target} reveals {val}.",
        ],
        "calorimetry": [
            "Differential scanning calorimetry for {target} indicates {val}.",
            "Thermal flux calorimeter on {target} recorded {val}.",
        ],
        "conductivity": [
            "Four-point probe resistance measurement of {target} measures {val}.",
            "Hall effect sensor on {target} confirms {val}.",
        ],
        "microscopy": [
            "Scanning electron micrograph of {target} shows {val}.",
            "Atomic force microscopy confirms {target} exhibits {val}.",
        ],
    }

    CANDIDATE_TEMPLATES = [
        "Rule: When {mat} is under {cond}, it induces {eff}",
        "Hypothesis: {mat} undergoes {eff} triggered by {cond}",
        "Theory: {eff} in {mat} is governed by {cond}",
        "Postulate: {cond} forces {mat} into {eff}",
    ]

    def __init__(self):
        super().__init__("science")

    def candidate_to_text(self, candidate: AbstractHypothesis, rng: random.Random) -> str:
        tmpl = rng.choice(self.CANDIDATE_TEMPLATES)
        mat = candidate.attributes.get("material", candidate.name)
        cond = candidate.attributes.get("condition", "ambient")
        eff = candidate.attributes.get("effect", "transformation")
        return tmpl.format(mat=mat, cond=cond, eff=eff)

    def evidence_to_text(self, evidence: AbstractEvidence, rng: random.Random) -> str:
        obs_type = evidence.observation_type
        tmpls = self.EVIDENCE_TEMPLATES.get(obs_type, ["Measurement for {target}: {val}."])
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
        mat_pool = self.OOD_MATERIALS if unseen_entities else self.STANDARD_MATERIALS
        mat_pool = list(mat_pool)
        rng.shuffle(mat_pool)

        selected_mats = mat_pool[:min(len(mat_pool), num_candidates)]
        while len(selected_mats) < num_candidates:
            selected_mats.append(f"Material_{len(selected_mats)+1}")

        candidates: List[AbstractHypothesis] = []
        for i, mat in enumerate(selected_mats):
            cond = rng.choice(self.CONDITIONS)
            eff = rng.choice(self.EFFECTS)
            c_id = f"rule_{i}_{mat}"
            candidates.append(
                AbstractHypothesis(
                    id=c_id,
                    name=mat,
                    category="scientific_rule",
                    attributes={"material": mat, "condition": cond, "effect": eff},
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
            obs_type = rng.choice(["spectroscopy", "calorimetry", "conductivity", "microscopy"])

            if to_eliminate:
                target_mat = to_eliminate[0].attributes["material"]
                # Form observation contradicting to_eliminate's predicted effect
                incomp_ids = {c.id for c in to_eliminate}
                obs_val = "complete stability, zero property deviation observed"

                ev = AbstractEvidence(
                    id=f"ev_step_{step_idx}_{target_mat}",
                    observation_type=obs_type,
                    target_entity=target_mat,
                    observed_value=obs_val,
                    incompatible_hypotheses=incomp_ids,
                    is_distractor=False,
                )
                evidence_sequence.append(ev)
            else:
                mat = rng.choice(selected_mats)
                ev = AbstractEvidence(
                    id=f"ev_step_{step_idx}_neutral_{mat}",
                    observation_type=obs_type,
                    target_entity=mat,
                    observed_value="baseline reference spectra",
                    incompatible_hypotheses=set(),
                    is_distractor=False,
                )
                evidence_sequence.append(ev)

        if target_viable_count == 0 and len(candidates) > 0:
            all_remaining = set(candidates) - {c for ev in evidence_sequence for c_id in ev.incompatible_hypotheses for c in candidates if c.id == c_id}
            if all_remaining:
                ev_conflict = AbstractEvidence(
                    id="ev_contradiction_science",
                    observation_type="spectroscopy",
                    target_entity="universal_reference",
                    observed_value="instrument artifact invalidated entire sample series",
                    incompatible_hypotheses={c.id for c in all_remaining},
                    is_distractor=False,
                )
                evidence_sequence.append(ev_conflict)

        for d in range(num_distractors):
            evidence_sequence.append(
                AbstractEvidence(
                    id=f"ev_distractor_{d}",
                    observation_type="spectroscopy",
                    target_entity=f"control_sample_{d+1}",
                    observed_value="standard baseline",
                    incompatible_hypotheses=set(),
                    is_distractor=True,
                )
            )

        steps = SymbolicOracle.compute_trajectory(candidates, evidence_sequence)

        state_tmpl = rng.choice(self.STATE_TEMPLATES)
        state_mat = candidates[0].name if candidates else "TestCompound"
        state_text = state_tmpl.format(mat=state_mat)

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
