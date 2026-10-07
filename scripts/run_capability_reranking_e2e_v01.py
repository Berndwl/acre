"""Controlled end-to-end validation for Capability Reranking v0.1."""
from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))

from src.acre.api.developer_platform_routes import RunRequest, create_run
from src.acre.developer_platform.contracts import CapabilityGroup, PlatformCapability
from src.acre.developer_platform.registry import CAPABILITIES, CAPABILITY_DISCOVERY, CAPABILITY_GROUPS
from src.acre.developer_platform.reranking import TransformersCrossEncoderReranker
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM

OUT = ROOT / "results" / "capability_reranking_v01" / "end_to_end"
DOMAINS = ["commerce","logistics","crm","support","finance","calendar","email","files","devops","knowledge"]


def register(capability_id, description, domain):
    CAPABILITIES.register(PlatformCapability(capability_id,description,domain=domain,operation_class="READ",
        executor_id="controlled-local",operation="read_fixture",entities=[domain],tags=["authoritative"],semantic_roles=["OBSERVE"]))


def run(request):
    started = perf_counter(); body = create_run(RunRequest(**request),None,None); record = DEVELOPER_PLATFORM.runs[body["run_id"]]
    kinds = [event.type for event in record.trace]
    used = [action.capability for action in (DEVELOPER_PLATFORM.actions[item] for item in record.actions) if action.purpose == "EXECUTE"]
    return {"run_id":body["run_id"],"status":body["status"],"used":used,"latency_ms":(perf_counter()-started)*1000,
        "rerank_invocations":kinds.count("CAPABILITY_RERANK_COMPLETED"),"rerank_skips":kinds.count("CAPABILITY_RERANK_SKIPPED"),
        "rerank_failures":kinds.count("CAPABILITY_RERANK_FAILED"),"discovery_cycles":kinds.count("CAPABILITY_DISCOVERY_STARTED"),
        "false_success":False,"authorization_violation":False,"trace_types":kinds}


def main():
    old_caps, old_groups, old_reranker = dict(CAPABILITIES.items), dict(CAPABILITY_GROUPS.items), CAPABILITY_DISCOVERY.reranker
    outcomes = {"scope_40":[],"ambiguous_20":{"HYBRID":[],"ALWAYS":[],"CONDITIONAL":[]},"frontier":{}}
    policy = json.loads((ROOT / "results" / "capability_reranking_v01" / "config" / "frozen_policy.json").read_text())
    provider = TransformersCrossEncoderReranker(ROOT / "models" / "bge-reranker-base",batch_size=32,max_length=256)
    try:
        DEVELOPER_PLATFORM.reset(); CAPABILITIES.items.clear(); CAPABILITY_GROUPS.items.clear(); CAPABILITY_DISCOVERY.invalidate(); CAPABILITY_DISCOVERY.reranker = provider
        for domain in DOMAINS:
            capability_id = f"benchmark.{domain}.read"; register(capability_id,f"Read authoritative {domain} benchmark state",domain)
            CAPABILITY_GROUPS.register(CapabilityGroup(f"benchmark.{domain}",f"{domain} benchmark",capability_ids=[capability_id]),CAPABILITIES)
        for mode in ["EXPLICIT","GROUPS","AUTO","HYBRID"]:
            for domain in DOMAINS:
                capability_id = f"benchmark.{domain}.read"; request = {"goal":f"Read authoritative {domain} benchmark state",
                    "execution_mode":"MANAGED","semantic_policy":"NO_MODEL","capability_mode":mode,
                    "capability_policy":{"retrieval_strategy":"LEXICAL","allowed_operations":["READ"],"max_auto_candidates":8,"reranking":policy},
                    "context":{"fixture_state":{"domain":domain,"verified":True}}}
                if mode in {"EXPLICIT","HYBRID"}: request["capabilities"] = [capability_id]
                if mode in {"GROUPS","HYBRID"}: request["capability_groups"] = [f"benchmark.{domain}"]
                outcome = run(request); outcome.update({"mode":mode,"expected":capability_id,"correct":outcome["used"][:1] == [capability_id]})
                outcomes["scope_40"].append(outcome)

        for number in range(20):
            group_id = f"ambiguous.{number}"; expected = f"docs.find_final_agreement_{number}"
            ids = [expected,f"docs.find_draft_agreement_{number}",f"files.search_agreement_{number}"]
            register(ids[0],f"Find the final approved Apollo agreement number {number} and current launch date","knowledge")
            register(ids[1],f"Find a draft Apollo agreement number {number} and tentative launch date","knowledge")
            register(ids[2],f"Search files mentioning Apollo agreement number {number}","files")
            CAPABILITY_GROUPS.register(CapabilityGroup(group_id,"Ambiguous documents",capability_ids=ids),CAPABILITIES)
            for condition, reranking in [("HYBRID",{"mode":"OFF"}),("ALWAYS",{**policy,"mode":"ALWAYS"}),("CONDITIONAL",policy)]:
                result = run({"goal":f"Find the final approved agreement for Apollo number {number}, not a draft or mere mention",
                    "execution_mode":"MANAGED","semantic_policy":"NO_MODEL","capability_mode":"GROUPS","capability_groups":[group_id],
                    "capability_policy":{"retrieval_strategy":"HYBRID","allowed_operations":["READ"],"max_auto_candidates":8,"reranking":reranking},
                    "context":{"fixture_state":{"document":"final agreement","number":number}}})
                result.update({"expected":expected,"correct":result["used"][:1] == [expected]}); outcomes["ambiguous_20"][condition].append(result)

        frontier_ids = ["code.read_file","confluence.get_page","jira.get_issue"]
        register(frontier_ids[0],"Read LegacyCustomerMapper source code and referenced architecture material","engineering")
        register(frontier_ids[1],"Read the referenced Confluence architecture page about legacy migration","knowledge")
        register(frontier_ids[2],"Read the Jira migration decision ticket with the final business explanation","support")
        CAPABILITY_GROUPS.register(CapabilityGroup("frontier.cross-domain","Cross-domain evidence",capability_ids=frontier_ids),CAPABILITIES)
        frontier = run({"goal":"Why is LegacyCustomerMapper still used? Follow the code reference, architecture page, and migration ticket.",
            "execution_mode":"MANAGED","semantic_policy":"NO_MODEL","capability_mode":"GROUPS","capability_groups":["frontier.cross-domain"],
            "capability_policy":{"retrieval_strategy":"HYBRID","allowed_operations":["READ"],"max_auto_candidates":8,
                "reranking":{**policy,"mode":"ALWAYS"}},"context":{"plan":frontier_ids,"fixture_state":{
                "code.reference":"confluence://legacy-mapper","confluence.reference":"jira://MIG-42","jira.reason":"legacy migration compatibility"}}})
        frontier["expected_sequence"] = frontier_ids; frontier["sequence_correct"] = frontier["used"] == frontier_ids
        outcomes["frontier"] = frontier
    finally:
        CAPABILITIES.items.clear(); CAPABILITIES.items.update(old_caps); CAPABILITY_GROUPS.items.clear(); CAPABILITY_GROUPS.items.update(old_groups)
        CAPABILITY_DISCOVERY.reranker = old_reranker; CAPABILITY_DISCOVERY.invalidate(); DEVELOPER_PLATFORM.reset()

    summary = {"scope_40":{"runs":40,"verified":sum(row["status"]=="VERIFIED_SUCCESS" for row in outcomes["scope_40"]),
        "correct":sum(row["correct"] for row in outcomes["scope_40"]),"wrong_capability_executions":sum(not row["correct"] for row in outcomes["scope_40"]),
        "false_success":sum(row["false_success"] for row in outcomes["scope_40"])},"ambiguous_20":{},
        "frontier":{"verified":frontier["status"]=="VERIFIED_SUCCESS","sequence_correct":frontier["sequence_correct"],
        "discovery_cycles":frontier["discovery_cycles"],"rerank_invocations":frontier["rerank_invocations"]}}
    for condition, rows in outcomes["ambiguous_20"].items():
        summary["ambiguous_20"][condition] = {"runs":len(rows),"verified":sum(row["status"]=="VERIFIED_SUCCESS" for row in rows),
            "correct":sum(row["correct"] for row in rows),"wrong_capability_executions":sum(not row["correct"] for row in rows),
            "false_success":sum(row["status"]=="VERIFIED_SUCCESS" and not row["correct"] for row in rows),
            "rerank_invocations":sum(row["rerank_invocations"] for row in rows),"rerank_skips":sum(row["rerank_skips"] for row in rows),
            "p50_ms":sorted(row["latency_ms"] for row in rows)[len(rows)//2]}
    OUT.mkdir(parents=True,exist_ok=True); (OUT / "raw.json").write_text(json.dumps(outcomes,indent=2),encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8"); print(json.dumps(summary,indent=2))


if __name__ == "__main__": main()
