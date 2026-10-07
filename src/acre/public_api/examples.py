"""Twenty product examples, all expressed as the same DecisionContext."""

from __future__ import annotations

from typing import Dict, Tuple

from .contracts import Candidate, CandidateType as T, DecisionContext, DecisionMode, EvidenceFact, PublicStatus as S


def f(key, value=None, status=S.UNKNOWN, **metadata):
    return EvidenceFact(key=key, value=value, status=status, metadata=metadata)


def c(identifier, kind, resolves=None, **metadata):
    if resolves:
        metadata["resolves"] = resolves
    return Candidate(id=identifier, type=kind, metadata=metadata)


EXAMPLES: Dict[str, Tuple[DecisionContext, DecisionMode, str]] = {
    "smart_home": (DecisionContext(goal="Keep the house comfortable", state=[f("boiler_state")], options=[c("read_boiler_state", T.OBSERVE, ["boiler_state"]), c("ask_model", T.MODEL)]), DecisionMode.OBSERVE, "read_boiler_state"),
    "proactive_reminder": (DecisionContext(goal="Trash bin outside", state=[f("goal_satisfied", True, S.VERIFIED)], options=[c("no_action", T.NO_ACTION)]), DecisionMode.NO_ACTION, "no_action"),
    "package_detection": (DecisionContext(goal="Notify only if package present", state=[f("package_present")], options=[c("second_camera_frame", T.OBSERVE, ["package_present"]), c("notify", T.ACTION, requires=["package_present"])]), DecisionMode.OBSERVE, "second_camera_frame"),
    "document_version": (DecisionContext(goal="Use current project plan", state=[f("current_plan", None, S.STALE)], options=[c("retrieve_latest_plan", T.RETRIEVE, ["current_plan"]), c("answer", T.MODEL)]), DecisionMode.RETRIEVE, "retrieve_latest_plan"),
    "inventory": (DecisionContext(goal="Ship order", state=[f("payment", "paid", S.VERIFIED), f("inventory", 5, S.STALE)], options=[c("ship", T.ACTION, requires=["payment", "inventory"]), c("refresh_inventory", T.OBSERVE, ["inventory"])]), DecisionMode.OBSERVE, "refresh_inventory"),
    "meeting_preparation": (DecisionContext(goal="Prepare meeting context", state=[f("latest_project_document")], options=[c("retrieve_latest_document", T.RETRIEVE, ["latest_project_document"]), c("load_all_history", T.RETRIEVE, cost=20)]), DecisionMode.RETRIEVE, "retrieve_latest_document"),
    "model_routing": (DecisionContext(goal="Format verified data", state=[f("invoice", {"total": 12}, S.VERIFIED)], options=[c("local_4b", T.MODEL, tier="SMALL_LOCAL"), c("local_27b", T.MODEL, tier="LARGE_LOCAL", estimated_cost=3)], metadata={"transformation_only": True}), DecisionMode.MODEL, "local_4b"),
    "model_avoidance": (DecisionContext(goal="Current battery level", state=[f("battery", 81, S.VERIFIED)], options=[c("answer_directly", T.ANSWER), c("local_model", T.MODEL)], metadata={"answer_available": True}), DecisionMode.ANSWER, "answer_directly"),
    "semantic_interpretation": (DecisionContext(goal="Interpret ambiguous policy", options=[c("local_12b", T.MODEL, semantic_work=True), c("no_action", T.NO_ACTION)], metadata={"semantic_ambiguity": True}), DecisionMode.MODEL, "local_12b"),
    "question_avoidance": (DecisionContext(goal="Schedule meeting", state=[f("participants", 4, S.VERIFIED), f("free_slot", "15:00", S.VERIFIED)], options=[c("schedule", T.ACTION, requires=["participants", "free_slot"]), c("ask_user", T.ASK_USER)]), DecisionMode.ANSWER, "schedule"),
    "question_required": (DecisionContext(goal="Order food", state=[f("food_restrictions")], options=[c("ask_user", T.ASK_USER, ["food_restrictions"], only_source=True)], metadata={"user_input_required": True}), DecisionMode.ASK_USER, "ask_user"),
    "failed_action": (DecisionContext(goal="Open smart door", state=[f("lock_state")], options=[c("retry", T.ACTION), c("check_lock_state", T.OBSERVE, ["lock_state"])]), DecisionMode.OBSERVE, "check_lock_state"),
    "conflicting_sensors": (DecisionContext(goal="Determine whether window is open", state=[f("window_open", None, S.CONFLICT)], options=[c("read_hinge_sensor", T.OBSERVE, ["window_open"]), c("ask_model", T.MODEL)]), DecisionMode.OBSERVE, "read_hinge_sensor"),
    "preference_freshness": (DecisionContext(goal="Choose preferred temperature", state=[f("temperature_preference", 22, S.STALE)], options=[c("inspect_recent_adjustments", T.OBSERVE, ["temperature_preference"]), c("use_old_preference", T.ACTION)]), DecisionMode.OBSERVE, "inspect_recent_adjustments"),
    "workflow_completion": (DecisionContext(goal="Submit purchase request", state=[f("manager_approval", True, S.VERIFIED), f("budget_verified")], options=[c("submit", T.ACTION, requires=["manager_approval", "budget_verified"]), c("check_budget", T.TOOL, ["budget_verified"], authoritative=True)]), DecisionMode.TOOL, "check_budget"),
    "travel": (DecisionContext(goal="Leave on time", state=[f("travel_duration", 25, S.STALE)], options=[c("refresh_travel_duration", T.TOOL, ["travel_duration"]), c("leave_now", T.ACTION, requires=["travel_duration"])]), DecisionMode.TOOL, "refresh_travel_duration"),
    "informational_message": (DecisionContext(goal="Only surface relevant messages", state=[f("goal_satisfied", True, S.VERIFIED)], options=[c("no_action", T.NO_ACTION), c("notify", T.ACTION)]), DecisionMode.NO_ACTION, "no_action"),
    "personal_file_search": (DecisionContext(goal="Answer from known document", state=[f("document_current", True, S.VERIFIED), f("document_content")], options=[c("retrieve_document", T.RETRIEVE, ["document_content"]), c("large_model", T.MODEL)]), DecisionMode.RETRIEVE, "retrieve_document"),
    "device_maintenance": (DecisionContext(goal="Determine if filter replacement is needed", state=[f("actual_usage")], options=[c("read_usage_meter", T.TOOL, ["actual_usage"], authoritative=True), c("use_calendar_age", T.ACTION)]), DecisionMode.TOOL, "read_usage_meter"),
    "world_model": (DecisionContext(goal="Predict energy setting effect", state=[f("actual_effect")], options=[c("simulate", T.WORLD_MODEL, ["actual_effect"], reliability=.4), c("measure_real_effect", T.OBSERVE, ["actual_effect"], reliability=.95)]), DecisionMode.OBSERVE, "measure_real_effect"),
}


def run_examples(engine) -> Dict[str, Dict[str, str]]:
    return {name: {"mode": result.mode.value, "selected": result.selected or ""}
            for name, (context, _, _) in EXAMPLES.items() if (result := engine.decide(context))}
