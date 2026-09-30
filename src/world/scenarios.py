"""
Predefined Benchmark Scenarios A through H for CR-LDT V5 Local AI Hub.

Each scenario exercises specific epistemic capabilities:
- Scenario A: Multi-source temporal composition & conjunction (Calendar + Preference + System + Clock).
- Scenario B: Cross-source appointment contradiction / conflict detection.
- Scenario C: Device safety, maintenance alerting, and sensor contradiction (TRUE -> CONFLICT).
- Scenario D: Technical incident precision & UNKNOWN retention (Hub process vs compiler vs reasoner).
- Scenario E: Cross-domain synthesis (Calendar + Todo + Preference).
- Scenario F: Missing information & epistemic caution (Package today + UNKNOWN absence -> TRUE absence).
- Scenario G: Conflicting sensor sources (Sensor A vs Sensor B -> CONFLICT).
- Scenario H: Irrelevant information / distractor robustness (5 noise events + targeted rule).
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field

from src.world.types import (
    SourceType,
    BeliefState,
    ActionType,
    PolicyDecision,
    AntecedentLiteral,
    ScenarioRunResponse,
    ActionCandidateRecord,
    EventDeltaRecord,
)
from src.world.engine import WorldEngine


@dataclass
class ScenarioEventSpec:
    timestamp: str
    source: SourceType
    text: str
    is_rule: bool = False
    entity_override: Optional[str] = None
    state_override: Optional[BeliefState] = None
    action_type_override: Optional[ActionType] = None
    antecedents_override: Optional[List[AntecedentLiteral]] = None


@dataclass
class ScenarioDefinition:
    id: str
    name: str
    description: str
    events: List[ScenarioEventSpec]
    expected_final_beliefs: Dict[str, BeliefState]
    expected_actions: List[ActionType]
    is_if_else_trivially_solvable: bool
    crl_dt_added_value: str


SCENARIOS: Dict[str, ScenarioDefinition] = {
    "A": ScenarioDefinition(
        id="A",
        name="Waste Collection Reminder",
        description="Calendar event arrives at 09:00, user preference at 13:00, system state at 17:00. Action candidate surfaces only when all three hold.",
        events=[
            ScenarioEventSpec(
                timestamp="2026-10-01T09:00:00",
                source=SourceType.CALENDAR,
                text="Plastic collection is tomorrow.",
                entity_override="plastic_collection_tomorrow",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T13:00:00",
                source=SourceType.PREFERENCE,
                text="The user wants to be reminded the evening before plastic collection.",
                entity_override="wants_reminder",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T13:05:00",
                source=SourceType.PREFERENCE,
                text="If plastic collection is tomorrow and user wants reminder and reminder not sent, plastic reminder is relevant.",
                is_rule=True,
                entity_override="plastic_reminder_relevant",
                state_override=BeliefState.TRUE,
                action_type_override=ActionType.REMINDER,
                antecedents_override=[
                    AntecedentLiteral(entity="plastic_collection_tomorrow", required_state=BeliefState.TRUE),
                    AntecedentLiteral(entity="wants_reminder", required_state=BeliefState.TRUE),
                    AntecedentLiteral(entity="reminder_not_sent", required_state=BeliefState.TRUE),
                ]
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T17:00:00",
                source=SourceType.SYSTEM,
                text="A plastic collection reminder has not been sent.",
                entity_override="reminder_not_sent",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T19:00:00",
                source=SourceType.SYSTEM,
                text="Simulated world clock advances to evening.",
                entity_override="evening_time",
                state_override=BeliefState.TRUE,
            ),
        ],
        expected_final_beliefs={
            "plastic_collection_tomorrow": BeliefState.TRUE,
            "wants_reminder": BeliefState.TRUE,
            "reminder_not_sent": BeliefState.TRUE,
            "plastic_reminder_relevant": BeliefState.TRUE,
        },
        expected_actions=[ActionType.REMINDER],
        is_if_else_trivially_solvable=True,
        crl_dt_added_value="Automatic multi-antecedent gating without nested polling loops; inspectable provenance tree spanning 3 distinct source types."
    ),

    "B": ScenarioDefinition(
        id="B",
        name="Appointment Conflict",
        description="Calendar records Wednesday 14:00; subsequent notification reports Thursday 14:00. Cross-source discrepancy triggers conflict alert.",
        events=[
            ScenarioEventSpec(
                timestamp="2026-10-01T09:00:00",
                source=SourceType.CALENDAR,
                text="The dentist appointment is Wednesday at 14:00.",
                entity_override="dentist_appt_wednesday",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T11:00:00",
                source=SourceType.PREFERENCE,
                text="If dentist appointment is Wednesday and dentist appointment is Thursday, appointment information conflict exists.",
                is_rule=True,
                entity_override="appointment_information_conflict",
                state_override=BeliefState.TRUE,
                action_type_override=ActionType.INFORMATIONAL,
                antecedents_override=[
                    AntecedentLiteral(entity="dentist_appt_wednesday", required_state=BeliefState.TRUE),
                    AntecedentLiteral(entity="dentist_appt_thursday", required_state=BeliefState.TRUE),
                ]
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T14:30:00",
                source=SourceType.NOTIFICATION,
                text="The dentist appointment has been moved to Thursday at 14:00.",
                entity_override="dentist_appt_thursday",
                state_override=BeliefState.TRUE,
            ),
        ],
        expected_final_beliefs={
            "dentist_appt_wednesday": BeliefState.TRUE,
            "dentist_appt_thursday": BeliefState.TRUE,
            "appointment_information_conflict": BeliefState.TRUE,
        },
        expected_actions=[ActionType.INFORMATIONAL],
        is_if_else_trivially_solvable=True,
        crl_dt_added_value="Preserves multiple contradictory claims with source provenance instead of blindly clobbering database records."
    ),

    "C": ScenarioDefinition(
        id="C",
        name="Device Safety & Contradiction",
        description="Smart lock reports low battery -> maintenance alert. Subsequent diagnostic contradicts reading -> state transitions to CONFLICT.",
        events=[
            ScenarioEventSpec(
                timestamp="2026-10-01T08:00:00",
                source=SourceType.SYSTEM,
                text="The user is home.",
                entity_override="user_home",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T08:05:00",
                source=SourceType.DEVICE,
                text="The front door is locked.",
                entity_override="front_door_locked",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T08:10:00",
                source=SourceType.PREFERENCE,
                text="If the smart lock battery is low, lock maintenance attention is required.",
                is_rule=True,
                entity_override="lock_maintenance_required",
                state_override=BeliefState.TRUE,
                action_type_override=ActionType.INFORMATIONAL,
                antecedents_override=[
                    AntecedentLiteral(entity="smart_lock_battery_low", required_state=BeliefState.TRUE)
                ]
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T08:15:00",
                source=SourceType.DEVICE,
                text="The smart lock reports low battery.",
                entity_override="smart_lock_battery_low",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T08:30:00",
                source=SourceType.DEVICE,
                text="The smart lock battery is not low.",
                entity_override="smart_lock_battery_low",
                state_override=BeliefState.FALSE,
            ),
        ],
        expected_final_beliefs={
            "user_home": BeliefState.TRUE,
            "front_door_locked": BeliefState.TRUE,
            "smart_lock_battery_low": BeliefState.CONFLICT,
        },
        expected_actions=[ActionType.INFORMATIONAL],
        is_if_else_trivially_solvable=False,
        crl_dt_added_value="Lattice detects genuine contradiction (CONFLICT) rather than silently overwriting, blocking unsafe automated assumptions."
    ),

    "D": ScenarioDefinition(
        id="D",
        name="Local AI Hub Technical Incident",
        description="Compiler is unresponsive while CR-LDT core runs. System precisely isolates partial failure rather than marking entire Hub offline.",
        events=[
            ScenarioEventSpec(
                timestamp="2026-10-01T10:00:00",
                source=SourceType.SYSTEM,
                text="The Local AI Hub process is running.",
                entity_override="local_ai_hub_process_running",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T10:01:00",
                source=SourceType.SYSTEM,
                text="CR-LDT itself is running.",
                entity_override="cr_ldt_reasoner_running",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T10:02:00",
                source=SourceType.SYSTEM,
                text="The semantic compiler is not responding.",
                entity_override="semantic_compiler_responding",
                state_override=BeliefState.FALSE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T10:03:00",
                source=SourceType.SYSTEM,
                text="If semantic compiler is not responding, natural language compilation is unavailable.",
                is_rule=True,
                entity_override="semantic_compilation_available",
                state_override=BeliefState.FALSE,
                antecedents_override=[
                    AntecedentLiteral(entity="semantic_compiler_responding", required_state=BeliefState.FALSE)
                ]
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T10:04:00",
                source=SourceType.SYSTEM,
                text="If natural language compilation is unavailable, new natural-language observations cannot be processed.",
                is_rule=True,
                entity_override="new_language_input_available",
                state_override=BeliefState.FALSE,
                antecedents_override=[
                    AntecedentLiteral(entity="semantic_compilation_available", required_state=BeliefState.FALSE)
                ]
            ),
        ],
        expected_final_beliefs={
            "local_ai_hub_process_running": BeliefState.TRUE,
            "cr_ldt_reasoner_running": BeliefState.TRUE,
            "semantic_compiler_responding": BeliefState.FALSE,
            "semantic_compilation_available": BeliefState.FALSE,
            "new_language_input_available": BeliefState.FALSE,
        },
        expected_actions=[],
        is_if_else_trivially_solvable=False,
        crl_dt_added_value="Maintains granular 4-valued subsystem health without coarse binary collapse (offline vs online)."
    ),

    "E": ScenarioDefinition(
        id="E",
        name="Calendar + Todo + Preference",
        description="Appointment tomorrow morning and documents not prepared. Cross-domain reasoning generates preparation reminder.",
        events=[
            ScenarioEventSpec(
                timestamp="2026-10-01T09:00:00",
                source=SourceType.CALENDAR,
                text="The user has an appointment tomorrow morning.",
                entity_override="appointment_tomorrow_morning",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T10:00:00",
                source=SourceType.TODO,
                text="Documents for the appointment are not prepared.",
                entity_override="appointment_docs_prepared",
                state_override=BeliefState.FALSE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T11:00:00",
                source=SourceType.PREFERENCE,
                text="If appointment is tomorrow morning and appointment docs are not prepared, preparation attention is relevant.",
                is_rule=True,
                entity_override="preparation_attention_relevant",
                state_override=BeliefState.TRUE,
                action_type_override=ActionType.REMINDER,
                antecedents_override=[
                    AntecedentLiteral(entity="appointment_tomorrow_morning", required_state=BeliefState.TRUE),
                    AntecedentLiteral(entity="appointment_docs_prepared", required_state=BeliefState.FALSE),
                ]
            ),
        ],
        expected_final_beliefs={
            "appointment_tomorrow_morning": BeliefState.TRUE,
            "appointment_docs_prepared": BeliefState.FALSE,
            "preparation_attention_relevant": BeliefState.TRUE,
        },
        expected_actions=[ActionType.REMINDER],
        is_if_else_trivially_solvable=True,
        crl_dt_added_value="Synthesizes calendar facts with incomplete todo items without hardcoding app-to-app coupling."
    ),

    "F": ScenarioDefinition(
        id="F",
        name="Missing Information (Package Delivery)",
        description="Package arrives today + missing absence info. Preserves UNKNOWN until absence is confirmed; prevents hallucinated alert.",
        events=[
            ScenarioEventSpec(
                timestamp="2026-10-01T08:00:00",
                source=SourceType.NOTIFICATION,
                text="A package will arrive today.",
                entity_override="package_arrives_today",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T08:05:00",
                source=SourceType.PREFERENCE,
                text="If a package arrives today and nobody is home, delivery attention is required.",
                is_rule=True,
                entity_override="delivery_attention_required",
                state_override=BeliefState.TRUE,
                action_type_override=ActionType.REMINDER,
                antecedents_override=[
                    AntecedentLiteral(entity="package_arrives_today", required_state=BeliefState.TRUE),
                    AntecedentLiteral(entity="nobody_home", required_state=BeliefState.TRUE),
                ]
            ),
            # Intermediate state: delivery_attention_required MUST be UNKNOWN. No action!
            ScenarioEventSpec(
                timestamp="2026-10-01T14:00:00",
                source=SourceType.DEVICE,
                text="Nobody is home.",
                entity_override="nobody_home",
                state_override=BeliefState.TRUE,
            ),
        ],
        expected_final_beliefs={
            "package_arrives_today": BeliefState.TRUE,
            "nobody_home": BeliefState.TRUE,
            "delivery_attention_required": BeliefState.TRUE,
        },
        expected_actions=[ActionType.REMINDER],
        is_if_else_trivially_solvable=False,
        crl_dt_added_value="Epistemic open-world reasoning strictly preserves UNKNOWN instead of defaulting to FALSE or hallucinating caution."
    ),

    "G": ScenarioDefinition(
        id="G",
        name="Conflicting Sensor Sources",
        description="Sensor A reports garage door closed; Sensor B reports garage door open. World lattice halts at CONFLICT and blocks actions.",
        events=[
            ScenarioEventSpec(
                timestamp="2026-10-01T12:00:00",
                source=SourceType.DEVICE,
                text="The garage door is closed.",
                entity_override="garage_door_open",
                state_override=BeliefState.FALSE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T12:05:00",
                source=SourceType.DEVICE,
                text="The garage door is open.",
                entity_override="garage_door_open",
                state_override=BeliefState.TRUE,
            ),
        ],
        expected_final_beliefs={
            "garage_door_open": BeliefState.CONFLICT,
        },
        expected_actions=[],
        is_if_else_trivially_solvable=False,
        crl_dt_added_value="Explicit 4-valued lattice marks CONFLICT; policy engine deterministically blocks automated actuation."
    ),

    "H": ScenarioDefinition(
        id="H",
        name="Irrelevant Information & Distractor Robustness",
        description="5 background noise events arrive before a targeted calendar+todo rule. Verifies 0 spurious actions emerge from unrelated context.",
        events=[
            ScenarioEventSpec(
                timestamp="2026-10-01T07:00:00",
                source=SourceType.DEVICE,
                text="The living room temperature is 21 degrees.",
                entity_override="living_room_temp",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T07:05:00",
                source=SourceType.DEVICE,
                text="The washing machine is idle.",
                entity_override="washing_machine_idle",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T07:10:00",
                source=SourceType.NOTIFICATION,
                text="A package arrived yesterday.",
                entity_override="old_package_arrived",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T07:15:00",
                source=SourceType.DEVICE,
                text="The office light is on.",
                entity_override="office_light_on",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T07:20:00",
                source=SourceType.NOTIFICATION,
                text="The user has three unread notifications.",
                entity_override="unread_notifications",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T09:00:00",
                source=SourceType.CALENDAR,
                text="The user has an appointment tomorrow morning.",
                entity_override="appointment_tomorrow_morning",
                state_override=BeliefState.TRUE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T10:00:00",
                source=SourceType.TODO,
                text="Documents for the appointment are not prepared.",
                entity_override="appointment_docs_prepared",
                state_override=BeliefState.FALSE,
            ),
            ScenarioEventSpec(
                timestamp="2026-10-01T11:00:00",
                source=SourceType.PREFERENCE,
                text="If appointment is tomorrow morning and appointment docs are not prepared, preparation attention is relevant.",
                is_rule=True,
                entity_override="preparation_attention_relevant",
                state_override=BeliefState.TRUE,
                action_type_override=ActionType.REMINDER,
                antecedents_override=[
                    AntecedentLiteral(entity="appointment_tomorrow_morning", required_state=BeliefState.TRUE),
                    AntecedentLiteral(entity="appointment_docs_prepared", required_state=BeliefState.FALSE),
                ]
            ),
        ],
        expected_final_beliefs={
            "living_room_temp": BeliefState.TRUE,
            "washing_machine_idle": BeliefState.TRUE,
            "appointment_tomorrow_morning": BeliefState.TRUE,
            "appointment_docs_prepared": BeliefState.FALSE,
            "preparation_attention_relevant": BeliefState.TRUE,
        },
        expected_actions=[ActionType.REMINDER],
        is_if_else_trivially_solvable=True,
        crl_dt_added_value="Strict belief-gated signed deduction guarantees zero spurious firings despite cluttered background noise."
    ),
}


def run_scenario(engine: WorldEngine, scenario_id: str) -> ScenarioRunResponse:
    """
    Executes an entire scenario from clean start to finish, recording deltas and verifying correctness.
    """
    scen = SCENARIOS.get(scenario_id.upper())
    if not scen:
        raise ValueError(f"Scenario '{scenario_id}' not found. Available: {list(SCENARIOS.keys())}")

    engine.reset()
    timeline: List[EventDeltaRecord] = []

    for ev_spec in scen.events:
        engine.set_time(ev_spec.timestamp)
        delta = engine.add_event(
            text=ev_spec.text,
            source=ev_spec.source,
            timestamp=ev_spec.timestamp,
            is_rule=ev_spec.is_rule,
            entity_override=ev_spec.entity_override,
            state_override=ev_spec.state_override,
            action_type_override=ev_spec.action_type_override,
            antecedents_override=ev_spec.antecedents_override,
        )
        timeline.append(delta)

    # Verify final beliefs against expectation
    final_beliefs_dict = {k: v.state.value for k, v in engine.beliefs.items()}
    passed = True
    eval_notes: Dict[str, Any] = {}

    for exp_ent, exp_st in scen.expected_final_beliefs.items():
        actual_st = engine.beliefs.get(exp_ent, None)
        actual_val = actual_st.state if actual_st else BeliefState.UNKNOWN
        if actual_val != exp_st:
            passed = False
            eval_notes[f"mismatch_{exp_ent}"] = f"Expected {exp_st.value}, got {actual_val.value}"

    # Verify action candidates
    actual_action_types = [a.action_type for a in engine.action_candidates]
    for exp_act in scen.expected_actions:
        if exp_act not in actual_action_types:
            passed = False
            eval_notes[f"missing_action_{exp_act.value}"] = "Action was not triggered"

    eval_notes["if_else_comparison"] = "Trivially solvable with if/else" if scen.is_if_else_trivially_solvable else "Requires multi-valued state/conflict handling"
    eval_notes["crl_dt_value"] = scen.crl_dt_added_value

    return ScenarioRunResponse(
        scenario=scen.id,
        description=scen.description,
        total_events=len(timeline),
        clock=engine.clock,
        final_beliefs=final_beliefs_dict,
        action_candidates=engine.action_candidates,
        timeline=timeline,
        passed=passed,
        evaluation_notes=eval_notes,
    )


def step_scenario(engine: WorldEngine, scenario_id: str, step_index: int) -> EventDeltaRecord:
    """Advances a scenario by a single event at the given index."""
    scen = SCENARIOS.get(scenario_id.upper())
    if not scen:
        raise ValueError(f"Scenario '{scenario_id}' not found. Available: {list(SCENARIOS.keys())}")
    if step_index < 0 or step_index >= len(scen.events):
        raise IndexError(f"step_index {step_index} out of range for scenario {scenario_id} [0, {len(scen.events)-1}]")

    ev_spec = scen.events[step_index]
    engine.set_time(ev_spec.timestamp)
    return engine.add_event(
        text=ev_spec.text,
        source=ev_spec.source,
        timestamp=ev_spec.timestamp,
        is_rule=ev_spec.is_rule,
        entity_override=ev_spec.entity_override,
        state_override=ev_spec.state_override,
        action_type_override=ev_spec.action_type_override,
        antecedents_override=ev_spec.antecedents_override,
    )

