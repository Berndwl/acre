"""
ACRE Playground Test Suite: Core Epistemics, Environments, and Leakage Defense.
Verifies:
1. Core: Belnap updates, rejection persistence, CONFLICT preservation, provenance, VOI costs.
2. Unknown Machine: Procedural mechanics, unseen scoring, stateful toggles, oracle isolation.
3. Software Explorer: Deterministic transitions, differential regression detection.
4. NPC World: Private model isolation, rumour diffusion, contradiction handling.
5. Strict Leakage Audits: Ensures zero oracle access during discovery.
"""

from __future__ import annotations
import pytest
from typing import Dict, List, Any

from src.acre.core.statuses import EpistemicStatus, ProposalPriority, ProvenanceType
from src.acre.core.types import Observation, Hypothesis, Action, ProvenanceRecord
from src.acre.core.reasoner import EpistemicReasoner
from src.acre.core.voi import VoiPlanner
from src.acre.core.session import AcreSession

from src.acre.environments.unknown_machine.simulator import HiddenMachineSimulator
from src.acre.environments.unknown_machine.adapter import UnknownMachineAdapter
from src.acre.environments.unknown_machine.baselines import run_unknown_machine_competition

from src.acre.environments.software_explorer.apps import SimulatedAuthApp
from src.acre.environments.software_explorer.adapter import SoftwareExplorerAdapter

from src.acre.environments.npc_world.simulator import NPCWorldSimulator
from src.acre.environments.npc_world.adapter import NPCWorldAdapter


# =========================================================================
# 1. CORE EPISTEMIC & REASONING TESTS
# =========================================================================

def test_core_belnap_updates_and_conflict_preservation():
    """Confirms observations update 4-valued lattice and contradictions produce CONFLICT."""
    reasoner = EpistemicReasoner()
    # Initial state
    reasoner.forward_chain(["X1", "X2"])
    assert reasoner.get_belief("X1") == "UNKNOWN"

    # Assert positive observation
    prov1 = ProvenanceRecord(origin_type=ProvenanceType.DIRECT_OBSERVATION, source_entity="sensor_A")
    reasoner.assert_evidence("X1", "TRUE", prov1)
    reasoner.forward_chain(["X1", "X2"])
    assert reasoner.get_belief("X1") == "TRUE"

    # Contradictory observation arrives from sensor B
    prov2 = ProvenanceRecord(origin_type=ProvenanceType.DIRECT_OBSERVATION, source_entity="sensor_B")
    reasoner.assert_evidence("X1", "FALSE", prov2)
    reasoner.forward_chain(["X1", "X2"])

    # MUST merge to CONFLICT (Lattice Top), NOT collapse to arbitrary truth or raise error
    assert reasoner.get_belief("X1") == "CONFLICT"


def test_core_rejected_hypotheses_retraction():
    """Confirms rejected hypotheses cannot silently remain active or keep deriving rules."""
    adapter = UnknownMachineAdapter(preset_name="Hidden Inhibitor", seed=42)
    session = AcreSession(session_id="test_retract", environment=adapter, budget_limit=10, seed=42)

    # Artificially inject a hypothesis and promote it to rule
    h = Hypothesis(
        id="hyp_fake_rule",
        description="Fake rule",
        subject="X1",
        target="Y3",
        status=EpistemicStatus.HYPOTHESIZED,
    )
    session.hypotheses_ledger[h.id] = h
    session._promote_hypothesis(h)
    assert any(r.id == "rule_hyp_fake_rule" for r in session.accepted_rules)

    # Now retract it
    session._retract_hypothesis(h)
    assert not any(r.id == "rule_hyp_fake_rule" for r in session.accepted_rules)


def test_core_voi_action_ranking_and_costs():
    """Verifies VOI ranks actions by expected information gain per unit cost."""
    planner = VoiPlanner(exploration_bonus=0.10)
    hyps = [
        Hypothesis(id="H1", description="X1 -> Y1", subject="X1", target="Y1", status=EpistemicStatus.HYPOTHESIZED),
        Hypothesis(id="H2", description="X2 -> Y2", subject="X2", target="Y2", status=EpistemicStatus.HYPOTHESIZED),
    ]
    actions = [
        Action(id="act_cheap", action_type="observe", target="X1", cost=1),
        Action(id="act_expensive", action_type="intervene", target="X1", cost=5),
        Action(id="act_unrelated", action_type="observe", target="Z9", cost=1),
    ]
    ranked, branches = planner.evaluate_actions(actions, hyps, {"X1": "UNKNOWN", "Z9": "TRUE"})

    assert len(ranked) == 3
    # act_cheap should have higher VOI than act_expensive due to lower denominator
    act_cheap = next(a for a in ranked if a.id == "act_cheap")
    act_exp = next(a for a in ranked if a.id == "act_expensive")
    assert act_cheap.expected_voi > act_exp.expected_voi
    assert "act_cheap" in branches


# =========================================================================
# 2. UNKNOWN MACHINE TESTS
# =========================================================================

def test_unknown_machine_stateful_toggle_and_reset():
    """Tests that stateful toggle inputs flip internal register and reset restores 0."""
    sim = HiddenMachineSimulator(preset_name="Stateful Toggle", seed=42)
    assert sim._internal_state["S1"] == 0

    # X4 pulses toggle S1
    sim.set_input("X4", 1)
    assert sim._internal_state["S1"] == 1

    sim.set_input("X4", 0)
    sim.set_input("X4", 1)
    assert sim._internal_state["S1"] == 0

    # Reset
    sim.reset()
    assert sim._internal_state["S1"] == 0


def test_unknown_machine_unseen_prediction_scoring():
    """Confirms evaluation of predictions on unseen test configurations works."""
    adapter = UnknownMachineAdapter(preset_name="Simple Logic", seed=42)
    # Rules matching Simple Logic: X1 -> Y1
    fake_discovered = [{"consequent": "Y1", "antecedents": [("X1", 1)]}]
    res = adapter.evaluate_unseen_predictions(fake_discovered, test_samples_count=5)

    assert "prediction_accuracy" in res
    assert 0.0 <= res["prediction_accuracy"] <= 1.0
    assert res["total_predictions"] == 5 * 3 # 5 samples * 3 outputs


def test_unknown_machine_competition():
    """Runs a mini competition across strategies and confirms non-empty metrics."""
    comp = run_unknown_machine_competition(preset_name="Simple Logic", budget=5, seed=42)
    assert "acre_voi" in comp["results"]
    assert "random" in comp["results"]
    assert "oracle" in comp["results"]
    assert comp["results"]["acre_voi"]["steps_executed"] > 0


# =========================================================================
# 3. SOFTWARE EXPLORER TESTS
# =========================================================================

def test_software_explorer_state_machine_and_regression():
    """Verifies authentication app locks on repeated invalid logins and detects regression."""
    adapter = SoftwareExplorerAdapter(preset_name="Regression Hunt", seed=42)
    session = AcreSession(session_id="test_sw", environment=adapter, budget_limit=10, seed=42)

    # Execute invalid login twice
    act_invalid = Action(id="act_login_invalid", action_type="execute_transition", target="login_invalid", cost=1)
    session.execute_action(act_invalid)
    session.execute_action(act_invalid)

    # In Regression Hunt (vB), 2 invalid logins triggers regression!
    pub = adapter.public_state()
    assert pub["detected_regressions_count"] >= 1
    assert "LOCKED" in pub["discovered_states"]


# =========================================================================
# 4. EPISTEMIC NPC WORLD TESTS
# =========================================================================

def test_npc_world_private_model_isolation():
    """Confirms Alice, Bob, and Diana have strictly private, non-shared models."""
    sim = NPCWorldSimulator(preset_name="Missing Package", seed=42)
    alice = sim.characters["Alice"]
    bob = sim.characters["Bob"]
    diana = sim.characters["Diana"]

    # Alice witnessed open door, but did NOT witness keycard log
    assert "warehouse_door_was_open" in alice.reasoner.beliefs
    assert "access_log_records_bob_entry" not in alice.reasoner.beliefs

    # Diana witnessed access log, but Alice cannot see it
    assert "access_log_records_bob_entry" in diana.reasoner.beliefs
    assert alice.reasoner.get_belief("access_log_records_bob_entry") == "UNKNOWN"


def test_npc_world_rumour_diffusion_and_provenance():
    """Verifies rumour diffusion chain tracks hop count and origin."""
    sim = NPCWorldSimulator(preset_name="Missing Package", seed=42)
    # Diana communicates to Alice
    sim.communicate("Diana", "Alice", "access_log_records_bob_entry", True)
    alice = sim.characters["Alice"]

    assert "access_log_records_bob_entry" in alice.heard_rumours
    r_alice = alice.heard_rumours["access_log_records_bob_entry"]
    assert r_alice.original_source == "Diana"
    assert r_alice.hop_count == 1

    # Alice shares with Charlie
    sim.communicate("Alice", "Charlie", "access_log_records_bob_entry", True)
    charlie = sim.characters["Charlie"]

    assert "access_log_records_bob_entry" in charlie.heard_rumours
    r_charlie = charlie.heard_rumours["access_log_records_bob_entry"]
    assert r_charlie.original_source == "Diana"
    assert r_charlie.hop_count == 2
    assert len(r_charlie.provenance_chain) >= 2


# =========================================================================
# 5. MANDATORY LEAKAGE DEFENSE TESTS (SECTION 65)
# =========================================================================

def test_leakage_defense_unknown_machine():
    """Verifies that ACRE agent cannot access hidden rules or ground truth."""
    adapter = UnknownMachineAdapter(preset_name="Hidden Inhibitor", seed=42)
    pub = adapter.public_state()

    # Public state must NOT expose hidden rules or internal registers
    assert "_hidden_rules" not in pub
    assert "hidden_rules" not in pub
    assert "_internal_state" not in pub
    assert "S1" not in pub["variables"] # Internal state S1 must be private!


def test_leakage_defense_software_explorer():
    """Verifies Software Explorer hides internal transitions and bug flags from agent view."""
    adapter = SoftwareExplorerAdapter(preset_name="Feature Flags", seed=42)
    pub = adapter.public_state()

    # Discovered states must only contain observed states, not the unvisited states
    assert "RUNTIME_EXCEPTION_500" not in pub["discovered_states"]


def test_leakage_defense_npc_world():
    """Verifies NPC World hides ground truth culprit and timeline from agent view."""
    adapter = NPCWorldAdapter(preset_name="Missing Package", seed=42)
    pub = adapter.public_state()

    # Public state must NOT expose true culprit or ground truth events
    assert "actual_culprit" not in pub
    assert "_ground_truth_events" not in pub
    assert "parking_lot_trunk" not in pub["variables"]
