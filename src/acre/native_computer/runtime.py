"""ACRE-controlled native action planning, execution and verification."""

from __future__ import annotations

from dataclasses import asdict
from time import sleep
from typing import Any, Dict, Optional
from uuid import uuid4

from .contracts import NativeAction


class NativeComputerRuntime:
    def __init__(self, provider):
        self.provider = provider
        self.actions: Dict[str, Dict[str, Any]] = {}

    def prepare(self, kind: str, window_title: str, target: Optional[str] = None,
                arguments: Optional[Dict[str, Any]] = None, expected_effect: Optional[Dict[str, Any]] = None,
                consequence: str = "READ_ONLY", authorized: bool = False) -> Dict[str, Any]:
        if consequence == "HIGH_IMPACT" and not authorized:
            status = "BLOCKED_AUTHORIZATION"
        else:
            self.provider.find_window(window_title)
            status = "READY"
        action = NativeAction(
            id=f"native_{uuid4().hex}", kind=kind.upper(), window_title=window_title,
            target=target, arguments=arguments or {}, expected_effect=expected_effect or {},
            consequence=consequence, authorized=authorized,
        )
        record = {**asdict(action), "status": status, "execution": None, "verification": None, "history": [{"status": status}]}
        self.actions[action.id] = record
        return record

    def execute(self, action_id: str) -> Dict[str, Any]:
        record = self.actions[action_id]
        if record["status"] != "READY":
            raise ValueError(f"Action is not ready: {record['status']}")
        kind = record["kind"]
        if kind == "SET_TEXT":
            result = self.provider.set_text(record["window_title"], record["target"], str(record["arguments"]["value"]))
        elif kind == "SET_CHECKED":
            result = self.provider.set_checked(record["window_title"], record["target"], bool(record["arguments"]["checked"]))
        elif kind == "CLICK":
            result = self.provider.click(record["window_title"], record["target"])
        elif kind == "KEYPRESS":
            result = self.provider.keypress(record["window_title"], int(record["arguments"]["virtual_key"]))
        else:
            raise ValueError(f"UNSUPPORTED_NATIVE_ACTION: {kind}")
        record["execution"] = result
        record["status"] = "EXECUTED_UNVERIFIED"
        record["history"].append({"status": record["status"], "result": result})
        return record

    def verify(self, action_id: str, settle_ms: int = 0) -> Dict[str, Any]:
        record = self.actions[action_id]
        if settle_ms:
            sleep(min(settle_ms, 5000) / 1000)
        expected = record["expected_effect"]
        observations = {}
        for target, value in expected.items():
            observation = self.provider.read_element(record["window_title"], target)
            observations[target] = observation
        matched = [observations[key]["value"] == value for key, value in expected.items()]
        status = "VERIFIED_SUCCESS" if matched and all(matched) else "VERIFIED_PARTIAL" if any(matched) else "VERIFIED_FAILURE"
        record["verification"] = {"expected": expected, "observed": observations, "provenance": "VERIFIED_CURRENT_RESULT"}
        record["status"] = status
        record["history"].append({"status": status, "verification": record["verification"]})
        return record

    def repair(self, action_id: str) -> Dict[str, Any]:
        record = self.actions[action_id]
        if record["status"] not in {"VERIFIED_FAILURE", "VERIFIED_PARTIAL"}:
            return {"action_id": action_id, "repair": "NONE", "reason": "No failed postcondition is available."}
        failed = [key for key, row in record["verification"]["observed"].items() if row["value"] != record["expected_effect"][key]]
        return {"action_id": action_id, "repair": "REOBSERVE_OR_TARGETED_REPAIR", "failed_postconditions": failed,
                "blind_retry": False, "reason": "Repair is limited to independently observed failed effects."}
