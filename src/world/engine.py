"""
Persistent World Model and Reasoning Engine for CR-LDT V5 Local AI Hub.

Maintains world state across time, supports incremental observation arrival,
distinguishes state retraction vs contradiction, executes CR-LDT V4.1
reasoning to fixed points with conjunction nodes, and exposes 'WHY NOW?' provenance.
"""

from __future__ import annotations
import json
import os
import re
from typing import Dict, List, Any, Optional, Tuple, Set
from datetime import datetime

from src.world.types import (
    SourceType,
    BeliefState,
    ActionType,
    PolicyDecision,
    ObservationRecord,
    WorldRuleRecord,
    WorldBeliefRecord,
    ActionCandidateRecord,
    EventDeltaRecord,
    AntecedentLiteral,
)
from src.world.conjunction import (
    decompose_rule,
    evaluate_conjunction_node,
    ConjunctionNode,
)
from src.world.policy import evaluate_action_policy
from src.playground.service import PlaygroundService
from src.playground.schemas import (
    ReasonRequest,
    EvidenceItem,
    RuleItem,
    EntityItem,
)
from src.playground.parser import clean_entity_clause, detect_clause_polarity


class WorldEngine:
    """
    Persistent in-memory World State and Incremental Reasoner.
    """

    def __init__(self, service: Optional[PlaygroundService] = None):
        self.service = service or PlaygroundService()
        self.clock: str = "2026-10-01T09:00:00"
        self.entities: Set[str] = set()
        self.observations: Dict[str, ObservationRecord] = {}
        self.rules: Dict[str, WorldRuleRecord] = {}
        self.beliefs: Dict[str, WorldBeliefRecord] = {}
        self.action_candidates: List[ActionCandidateRecord] = []
        self.events: List[EventDeltaRecord] = []
        self._obs_counter = 0
        self._event_counter = 0
        self._action_counter = 0

    def reset(self):
        """Resets the persistent world to a clean initial state."""
        self.clock = "2026-10-01T09:00:00"
        self.entities.clear()
        self.observations.clear()
        self.rules.clear()
        self.beliefs.clear()
        self.action_candidates.clear()
        self.events.clear()
        self._obs_counter = 0
        self._event_counter = 0
        self._action_counter = 0

    def set_time(self, time_iso: str):
        """Advances or updates the simulated world clock."""
        self.clock = time_iso

    def register_rule(self, rule: WorldRuleRecord):
        """Explicitly registers a rule or user preference into the world."""
        self.rules[rule.id] = rule
        for ant in rule.antecedents:
            self.entities.add(ant.entity)
        self.entities.add(rule.consequent_entity)

    def add_event(
        self,
        text: str,
        source: SourceType,
        source_detail: Optional[str] = None,
        timestamp: Optional[str] = None,
        is_rule: bool = False,
        entity_override: Optional[str] = None,
        state_override: Optional[BeliefState] = None,
        action_type_override: Optional[ActionType] = None,
        antecedents_override: Optional[List[AntecedentLiteral]] = None,
        retracts_previous: bool = False,
    ) -> EventDeltaRecord:
        """
        Processes an incrementally arriving event:
        1. Compiles observation / rule.
        2. Merges into world state (handling retraction vs contradiction).
        3. Executes CR-LDT reasoning to fixed point.
        4. Detects belief delta and newly satisfiable action candidates.
        5. Computes 'WHY NOW?' provenance.
        """
        ts = timestamp or self.clock
        self._event_counter += 1
        event_id = f"evt_{self._event_counter:03d}"

        entities_before = set(self.entities)
        beliefs_before = {k: v.state for k, v in self.beliefs.items()}
        actions_before = set(a.id for a in self.action_candidates)

        # 1. Parse Event: Rule vs Observation
        is_rule_stmt = is_rule or antecedents_override is not None or text.lower().startswith("if ")

        newly_created_obs_id: Optional[str] = None

        if is_rule_stmt:
            # Register rule
            rule_id = f"rule_{len(self.rules) + 1:03d}"
            if antecedents_override:
                ants = antecedents_override
                conseq_ent = entity_override or "derived_goal"
                conseq_st = state_override or BeliefState.TRUE
            else:
                ants, conseq_ent, conseq_st = self._parse_rule_text(text)

            rule_rec = WorldRuleRecord(
                id=rule_id,
                name=f"Rule: {conseq_ent}",
                antecedents=ants,
                consequent_entity=conseq_ent,
                consequent_state=conseq_st,
                action_type=action_type_override,
                text=text,
                source=source,
                is_preference=(source == SourceType.PREFERENCE),
            )
            self.register_rule(rule_rec)
        else:
            # Observation
            self._obs_counter += 1
            obs_id = f"obs_{self._obs_counter:03d}"
            newly_created_obs_id = obs_id

            if entity_override and state_override:
                ent_name = entity_override
                ent_state = state_override
            else:
                ent_name, ent_state = self._parse_observation_text(text)

            self.entities.add(ent_name)

            # Handle temporal retraction vs contradiction:
            # If explicitly marked as retracting previous observation, supersede older active observations for this entity.
            # Otherwise, keep both active, allowing the lattice to detect CONFLICT if they disagree.
            if retracts_previous:
                for existing_id, existing_obs in self.observations.items():
                    if existing_obs.entity == ent_name and existing_obs.is_active:
                        existing_obs.is_active = False
                        existing_obs.superseded_by = obs_id

            obs_rec = ObservationRecord(
                id=obs_id,
                timestamp=ts,
                source=source,
                source_detail=source_detail,
                text=text,
                entity=ent_name,
                state=ent_state,
                confidence=0.99,
                is_active=True,
                retracts_previous=retracts_previous,
            )
            self.observations[obs_id] = obs_rec

        # 2. Run CR-LDT Reasoning
        iterations, fixed_point = self._run_reasoning_to_fixed_point()

        # 3. Detect Action Candidates
        new_actions: List[ActionCandidateRecord] = []
        for r_id, rule in self.rules.items():
            if rule.action_type:
                conseq_state = self.beliefs.get(rule.consequent_entity, None)
                if conseq_state and conseq_state.state == rule.consequent_state:
                    # Check if already triggered
                    already_triggered = any(
                        a.subject == rule.consequent_entity and a.required_belief == rule.consequent_state.value
                        for a in self.action_candidates
                    )
                    if not already_triggered:
                        self._action_counter += 1
                        act_id = f"act_{self._action_counter:03d}"
                        pol_decision, pol_reason = evaluate_action_policy(
                            action_type=rule.action_type,
                            subject=rule.consequent_entity,
                            belief_state=conseq_state.state,
                            is_conflict=(conseq_state.state == BeliefState.CONFLICT)
                        )
                        # Build 'WHY NOW?'
                        why_now_text = self._explain_why_now(rule, event_id, text, ts)
                        proof_summary = conseq_state.proof_summary or f"Derived from {rule.name}"

                        act_rec = ActionCandidateRecord(
                            id=act_id,
                            action_type=rule.action_type,
                            subject=rule.consequent_entity,
                            required_belief=rule.consequent_state.value,
                            decision=pol_decision,
                            reason=pol_reason,
                            why_now=why_now_text,
                            proof_summary=proof_summary,
                            triggering_event_id=event_id,
                            timestamp=ts,
                        )
                        self.action_candidates.append(act_rec)
                        new_actions.append(act_rec)

        # 4. Compute Event Delta
        new_entities = sorted(list(self.entities - entities_before))
        new_beliefs: List[Dict[str, str]] = []
        changed_beliefs: List[Dict[str, Any]] = []
        new_derived: List[Dict[str, str]] = []

        for ent, belief_rec in self.beliefs.items():
            prev_st = beliefs_before.get(ent, BeliefState.UNKNOWN)
            curr_st = belief_rec.state
            if prev_st == BeliefState.UNKNOWN and curr_st != BeliefState.UNKNOWN:
                new_beliefs.append({"entity": ent, "state": curr_st.value})
                if not belief_rec.is_evidence:
                    new_derived.append({"entity": ent, "state": curr_st.value})
            elif prev_st != BeliefState.UNKNOWN and prev_st != curr_st:
                changed_beliefs.append({
                    "entity": ent,
                    "previousState": prev_st.value,
                    "newState": curr_st.value,
                })

        delta_record = EventDeltaRecord(
            event_id=event_id,
            timestamp=ts,
            source=source,
            text=text,
            new_entities=new_entities,
            new_beliefs=new_beliefs,
            changed_beliefs=changed_beliefs,
            new_derived_beliefs=new_derived,
            new_action_candidates=new_actions,
            reasoning_iterations=iterations,
            fixed_point_reached=fixed_point,
        )
        self.events.append(delta_record)
        return delta_record

    def _run_reasoning_to_fixed_point(self, max_outer_steps: int = 8) -> Tuple[int, bool]:
        """
        Runs recurrent deduction coupling CR-LDT V4.1 with explicit Belnap conjunctions.
        """
        if not self.service.initialized:
            self.service.initialize()

        # Step A: Collect active direct evidence
        entity_evidence_map: Dict[str, List[ObservationRecord]] = {}
        for obs in self.observations.values():
            if obs.is_active:
                entity_evidence_map.setdefault(obs.entity, []).append(obs)

        current_beliefs: Dict[str, BeliefState] = {}
        for ent in self.entities:
            active_obs = entity_evidence_map.get(ent, [])
            if not active_obs:
                current_beliefs[ent] = BeliefState.UNKNOWN
            else:
                # Check for contradiction across active observations
                has_true = any(o.state == BeliefState.TRUE for o in active_obs)
                has_false = any(o.state == BeliefState.FALSE for o in active_obs)
                has_conflict = any(o.state == BeliefState.CONFLICT for o in active_obs)
                if has_conflict or (has_true and has_false):
                    current_beliefs[ent] = BeliefState.CONFLICT
                elif has_true:
                    current_beliefs[ent] = BeliefState.TRUE
                else:
                    current_beliefs[ent] = BeliefState.FALSE

        # Step B: Decompose all rules into conjunction nodes and rule edges
        conjunction_nodes: List[ConjunctionNode] = []
        crldt_rule_edges: List[Tuple[str, str, int, str]] = []  # (src, target, rtype, rule_id)

        for r_id, rule in self.rules.items():
            nodes, final_edge = decompose_rule(rule)
            conjunction_nodes.extend(nodes)
            if final_edge:
                crldt_rule_edges.append((final_edge[0], final_edge[1], final_edge[2], r_id))

        # Iterative fixed-point loop
        iterations = 0
        fixed_point = False

        for outer_step in range(max_outer_steps):
            iterations += 1
            prev_snapshot = dict(current_beliefs)

            # 1. Update conjunction nodes
            for c_node in conjunction_nodes:
                c_val = evaluate_conjunction_node(c_node, current_beliefs)
                current_beliefs[c_node.id] = c_val

            # 2. Build ReasonRequest for CR-LDT V4.1
            all_graph_entities = list(set(list(self.entities) + [cn.id for cn in conjunction_nodes]))
            evidence_items: List[EvidenceItem] = []

            for ent_name in all_graph_entities:
                st = current_beliefs.get(ent_name, BeliefState.UNKNOWN)
                if st != BeliefState.UNKNOWN:
                    evidence_items.append(EvidenceItem(
                        entity=ent_name,
                        state=st.value,
                        confidence=1.0,
                        source="world_state",
                    ))

            rule_items: List[RuleItem] = []
            for src_name, tgt_name, rtype, r_id in crldt_rule_edges:
                rule_items.append(RuleItem(
                    source=src_name,
                    target=tgt_name,
                    rule_type=rtype,
                    confidence=1.0,
                    text=self.rules[r_id].text if r_id in self.rules else None,
                ))

            req = ReasonRequest(
                entities=all_graph_entities,
                evidence=evidence_items,
                rules=rule_items,
                steps=2,
            )

            res = self.service.reason(req)

            # Update beliefs from CR-LDT output
            for b_item in res.beliefs:
                st_enum = BeliefState(b_item.state)
                # Monotonic or rule update
                if b_item.entity in self.entities:
                    current_beliefs[b_item.entity] = st_enum

            # Check convergence
            if all(current_beliefs.get(k) == prev_snapshot.get(k) for k in current_beliefs):
                fixed_point = True
                break

        # Save to persistent beliefs record
        for ent in self.entities:
            st = current_beliefs.get(ent, BeliefState.UNKNOWN)
            active_obs = entity_evidence_map.get(ent, [])
            is_ev = len(active_obs) > 0
            obs_ids = [o.id for o in active_obs]

            proof_text = self._build_proof_summary(ent, st, is_ev, active_obs)

            self.beliefs[ent] = WorldBeliefRecord(
                entity=ent,
                state=st,
                viability=1.0 if st == BeliefState.TRUE else 0.0,
                is_evidence=is_ev,
                source_observation_ids=obs_ids,
                last_updated=self.clock,
                proof_summary=proof_text,
            )

        return iterations, fixed_point

    def _explain_why_now(
        self,
        rule: WorldRuleRecord,
        event_id: str,
        event_text: str,
        timestamp: str
    ) -> str:
        """
        Explains which newly arrived event completed the antecedent preconditions.
        """
        completed_literals = []
        for ant in rule.antecedents:
            b = self.beliefs.get(ant.entity, None)
            st_str = b.state.value if b else "UNKNOWN"
            completed_literals.append(f"{ant.entity} = {st_str}")

        conditions_str = " AND ".join(completed_literals)
        return (
            f"Candidate became relevant at {timestamp} because Event #{event_id} "
            f"('{event_text}') completed antecedent set: [{conditions_str}]."
        )

    def _build_proof_summary(
        self,
        entity: str,
        state: BeliefState,
        is_evidence: bool,
        active_obs: List[ObservationRecord]
    ) -> str:
        """Constructs human-readable provenance and proof chain."""
        if is_evidence:
            obs_summaries = [f"Observation #{o.id} ({o.source.value}: '{o.text}')" for o in active_obs]
            return f"Direct evidence from: {'; '.join(obs_summaries)}"

        # Search which rule derived this
        for r in self.rules.values():
            if r.consequent_entity == entity and r.consequent_state == state:
                ant_details = []
                for ant in r.antecedents:
                    b = self.beliefs.get(ant.entity)
                    st = b.state.value if b else "UNKNOWN"
                    ant_details.append(f"{ant.entity}={st}")
                return f"Derived via {r.name} from [{', '.join(ant_details)}]"

        return "Default ungrounded prior"

    def _parse_rule_text(self, text: str) -> Tuple[List[AntecedentLiteral], str, BeliefState]:
        """Simple rule parser for conditional sentences."""
        clean = text.strip()
        if clean.lower().startswith("if "):
            clean = clean[3:]
        parts = clean.split(",")
        if len(parts) >= 2:
            ant_part = parts[0]
            conseq_part = ",".join(parts[1:])
        elif " then " in clean.lower():
            ant_part, conseq_part = clean.lower().split(" then ", 1)
        else:
            ant_part, conseq_part = clean, "goal"

        # Split conjunctions in antecedent
        sub_clauses = [c.strip() for c in re.split(r'\band\b', ant_part, flags=re.IGNORECASE) if c.strip()]
        antecedents: List[AntecedentLiteral] = []
        for c in sub_clauses:
            pol = detect_clause_polarity(c)
            ent = clean_entity_clause(c)
            antecedents.append(AntecedentLiteral(
                entity=ent,
                required_state=BeliefState.TRUE if pol == "TRUE" else BeliefState.FALSE
            ))

        conseq_pol = detect_clause_polarity(conseq_part)
        conseq_ent = clean_entity_clause(conseq_part)
        return antecedents, conseq_ent, (BeliefState.TRUE if conseq_pol == "TRUE" else BeliefState.FALSE)

    def _parse_observation_text(self, text: str) -> Tuple[str, BeliefState]:
        """Extracts canonical entity and truth polarity from an observation."""
        pol = detect_clause_polarity(text)
        ent = clean_entity_clause(text)
        return ent, (BeliefState.TRUE if pol == "TRUE" else BeliefState.FALSE)

    # =========================================================================
    # Inspection Methods
    # =========================================================================

    def get_world(self) -> Dict[str, Any]:
        """Returns the full persistent world snapshot."""
        return {
            "clock": self.clock,
            "entities": sorted(list(self.entities)),
            "observations": [o.model_dump() for o in self.observations.values()],
            "rules": [r.model_dump() for r in self.rules.values()],
            "beliefs": {k: v.model_dump() for k, v in self.beliefs.items()},
            "action_candidates": [a.model_dump() for a in self.action_candidates],
            "total_events": len(self.events),
        }

    def get_beliefs(self) -> Dict[str, Dict[str, Any]]:
        """Returns current belief states and proof summaries."""
        return {k: v.model_dump() for k, v in self.beliefs.items()}

    def get_events(self) -> List[Dict[str, Any]]:
        """Returns the complete event history with deltas."""
        return [e.model_dump() for e in self.events]

    def get_actions(self) -> List[Dict[str, Any]]:
        """Returns all proposed action candidates with policy decisions."""
        return [a.model_dump() for a in self.action_candidates]
