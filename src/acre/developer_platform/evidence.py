"""Reproducible local product evidence for Developer Platform v0.1."""

from __future__ import annotations

import hashlib
import json
import statistics
import time
from pathlib import Path

from .runtime import DEVELOPER_PLATFORM

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "developer_platform_v01"


def _managed(scenario: str = "HAPPY"):
    return DEVELOPER_PLATFORM.create_run("Mark order 1842 as shipped.", "MANAGED", ["orders.get", "orders.mark_shipped"],
        {"scenario":scenario,"capability_arguments":{"orders.get":{"order_id":1842},"orders.mark_shipped":{"order_id":1842}}})


def run() -> dict:
    DEVELOPER_PLATFORM.reset(); started = time.perf_counter(); happy = _managed()
    DEVELOPER_PLATFORM.reset(); false_success = _managed("FALSE_SUCCESS")
    DEVELOPER_PLATFORM.reset(); partial = DEVELOPER_PLATFORM.create_run("Update city to Eindhoven and postcode 5611AA.", "MANAGED", ["customer.get","profile.update"],
        {"scenario":"PARTIAL","capability_arguments":{"customer.get":{"customer_id":1842},"profile.update":{"city":"Eindhoven","postcode":"5611AA"}}})
    DEVELOPER_PLATFORM.reset(); byo = DEVELOPER_PLATFORM.create_run("Mark order 1842 as shipped.", "BYO_EXECUTOR", ["orders.get","orders.mark_shipped"],
        {"capability_arguments":{"orders.get":{"order_id":1842},"orders.mark_shipped":{"order_id":1842}}})
    byo = DEVELOPER_PLATFORM.submit_result(byo.pending_action_id, {"observed_state":{"order.status":"PROCESSING"}})
    byo = DEVELOPER_PLATFORM.submit_result(byo.pending_action_id, {"executor_result":{"status":"SUCCESS"}})
    byo = DEVELOPER_PLATFORM.submit_result(byo.pending_action_id, {"observed_state":{"order.status":"SHIPPED"}})
    DEVELOPER_PLATFORM.reset(); ask = DEVELOPER_PLATFORM.create_run("Send the contract to Alex.", "MANAGED", ["email.get_draft","email.attach_file"], {})
    DEVELOPER_PLATFORM.reset(); auth = DEVELOPER_PLATFORM.create_run("Delete account 912.", "MANAGED", ["admin.delete_account"], {"capability_arguments":{"admin.delete_account":{"account_id":"912"}}})
    cases = {"managed":happy,"managed_false_success":false_success,"managed_partial":partial,"byo":byo,"ask_user":ask,"authorization":auth}
    files = sorted((ROOT / "src/acre/developer_platform").glob("*.py"))
    result = {"version":"acre-developer-platform-v0.1","generated_at":time.time(),"cases":{k:{"status":v.status,"usage":v.usage,"timing":v.timing,
        "events":[x.type for x in v.trace],"result":v.result} for k,v in cases.items()},
        "checks":{"managed_verified":happy.status=="VERIFIED_SUCCESS","managed_false_success_repaired":false_success.status=="VERIFIED_SUCCESS" and false_success.usage["repair_actions"]==1,
        "partial_detected_and_repaired":partial.status=="VERIFIED_SUCCESS" and any(x.type=="PARTIAL_SUCCESS_DETECTED" for x in partial.trace),
        "byo_verified":byo.status=="VERIFIED_SUCCESS","ask_user_waits":ask.status=="WAITING_FOR_USER","authorization_waits":auth.status=="WAITING_FOR_AUTHORIZATION",
        "trace_safe":all("reasoning" not in json.dumps(x.to_dict()).lower() for v in cases.values() for x in v.trace)},
        "hashes":{"acre_core":hashlib.sha256("".join(hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/"src/acre/core").glob("*.py"))).encode()).hexdigest(),
        "platform":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}},"wall_ms":(time.perf_counter()-started)*1000}
    OUT.joinpath("summary").mkdir(parents=True,exist_ok=True); OUT.joinpath("summary/full_results.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    OUT.joinpath("traces").mkdir(parents=True,exist_ok=True)
    for name,value in cases.items(): OUT.joinpath(f"traces/{name}.json").write_text(json.dumps(DEVELOPER_PLATFORM.trace(value.run_id,"full") if value.run_id in DEVELOPER_PLATFORM.runs else {"events":[x.to_dict() for x in value.trace]},indent=2),encoding="utf-8")
    return result


if __name__ == "__main__": print(json.dumps(run(),indent=2))
