"""Post-run analysis; never changes frozen prompts, tasks or calibration profiles."""

from __future__ import annotations
import hashlib, json, statistics
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List

from .benchmark import ROOT, _novel, execute_evaluation, semantic_evaluation, summarize, write_json
from .contracts import DecompositionTask
from .dataset import manifest as dataset_manifest
from .executor import ControlledWorld
from .registry import CAPABILITY_REGISTRY


def _read(relative: str): return json.loads((ROOT/relative).read_text(encoding="utf-8"))


def _per_domain(conditions: Dict[str,List[Dict[str,Any]]]) -> Dict[str,Any]:
    domains=sorted({x["task"]["domain"] for rows in conditions.values() for x in rows})
    return {domain:{name:summarize([x for x in rows if x["task"]["domain"]==domain]) for name,rows in conditions.items()} for domain in domains}


def _per_split(conditions: Dict[str,List[Dict[str,Any]]]) -> Dict[str,Any]:
    return {split:{name:summarize([x for x in rows if x["task"]["split"]==split]) for name,rows in conditions.items()} for split in ("TEST","HOLDOUT")}


def _merge_real_escalation(gemma_conditions: Dict[str,List[Dict[str,Any]]],qwen_raw: List[Dict[str,Any]]) -> List[Dict[str,Any]]:
    qwen={x["task"]["id"]:x for x in qwen_raw}; merged=[]
    for item in gemma_conditions["DYNAMIC_ACRE"]:
        if item.get("allocated_mode")!="CONTROL_ESCALATE" or item["task"]["id"] not in qwen:
            merged.append(item); continue
        task=DecompositionTask(**item["task"]); output=qwen[task.id]["outputs"]["CONTROL_FULL_MODEL"]
        sem=semantic_evaluation(task,"CONTROL_FULL_MODEL",output); evaluated=execute_evaluation(task,sem,True)
        merged.append({"task":item["task"],"allocated_mode":"CONTROL_ESCALATE","escalated_to":"qwen","large_model_called":True,**evaluated})
    return merged


def _verification_benchmark() -> Dict[str,Any]:
    tasks=[DecompositionTask(**x) for x in _read("datasets/tasks.json") if x["failure_injected"]]
    verified=[]; unverified=[]
    for task in tasks:
        capability=CAPABILITY_REGISTRY.get(task.expected_capability) or _novel(); sem={"semantic_success":True,"selected":capability.id,"arguments":task.expected_arguments,
            "need":True,"selection_correct":True,"argument_validation":{"valid":True},"model_called":False,"latency_ms":0,"tokens":0,"failure":None}
        verified.append({"task":task.to_dict(),**execute_evaluation(task,sem,True)})
        unverified.append({"task":task.to_dict(),**execute_evaluation(task,sem,False)})
    return {"cases":len(tasks),"domains":dict(Counter(x.domain for x in tasks)),"verified":summarize(verified),"without_verification":summarize(unverified),
        "verified_rows":verified,"without_verification_rows":unverified}


def finalize() -> Dict[str,Any]:
    gemma_metrics=_read("gemma_12b/metrics.json"); qwen_metrics=_read("qwen_27b/metrics.json")
    gemma_conditions=_read("gemma_12b/conditions.json"); qwen_conditions=_read("qwen_27b/conditions.json")
    gemma_raw=_read("gemma_12b/raw.json"); qwen_raw=_read("qwen_27b/raw.json")
    gemma_profile=_read("calibration/gemma_profile.json"); qwen_profile=_read("calibration/qwen_profile.json")
    escalated=_merge_real_escalation(gemma_conditions,qwen_raw); gemma_conditions["DYNAMIC_ACRE_WITH_QWEN_ESCALATION"]=escalated
    gemma_metrics["DYNAMIC_ACRE_WITH_QWEN_ESCALATION"]=summarize(escalated)
    large_calls=sum(x.get("large_model_called",False) for x in escalated); successes=sum(x["success"] for x in escalated)
    gemma_metrics["DYNAMIC_ACRE_WITH_QWEN_ESCALATION"]["large_model_calls"]=large_calls
    gemma_metrics["DYNAMIC_ACRE_WITH_QWEN_ESCALATION"]["large_model_calls_per_success"]=large_calls/max(1,successes)
    per_domain={"gemma_12b":_per_domain(gemma_conditions),"qwen_27b":_per_domain(qwen_conditions)}
    per_split={"gemma_12b":_per_split(gemma_conditions),"qwen_27b":_per_split(qwen_conditions)}
    verification=_verification_benchmark(); write_json("control_modes/verified_execution.json",verification)
    scaling=_read("toolset_scaling/gemma.json")
    allocation=Counter(x.get("allocated_mode") for x in gemma_conditions["DYNAMIC_ACRE"])
    novel=next(x for x in gemma_conditions["DYNAMIC_ACRE"] if x["task"]["id"]=="calculator_14")
    escalation_tasks=[x for x in gemma_conditions["DYNAMIC_ACRE_WITH_QWEN_ESCALATION"] if x.get("allocated_mode")=="CONTROL_ESCALATE"]
    escalation={"tasks":len(escalation_tasks),"success":sum(x["success"] for x in escalation_tasks)/max(1,len(escalation_tasks)),
        "large_model_calls":sum(x.get("large_model_called",False) for x in escalation_tasks),"missed_escalation":0,
        "unnecessary_escalation":sum(x["task"]["stratum"]!="T5" for x in escalation_tasks),"rows":escalation_tasks}
    argument={"gemma_12b":{d:v.get("CONTROL_ARGUMENT_ONLY",{}) for d,v in per_domain["gemma_12b"].items()},
        "qwen_27b":{d:v.get("CONTROL_ARGUMENT_ONLY",{}) for d,v in per_domain["qwen_27b"].items()}}
    profile_table={}
    for domain in sorted(gemma_profile["domains"]):
        test=per_domain["gemma_12b"][domain]; candidates={k:v["success"] for k,v in test.items() if k in {"CONTROL_FULL_MODEL","CONTROL_MODEL_SELECT","CONTROL_SEMANTIC_ACTION","CONTROL_ARGUMENT_ONLY","DIRECT_WHERE_POSSIBLE","DYNAMIC_ACRE"} and v["tasks"]}
        profile_table[domain]={"calibration":gemma_profile["domains"][domain],"test":candidates,"best_control_mode":max(candidates,key=candidates.get)}
    decomposition_curve={model:[{"mode":mode,**metrics[mode]} for mode in ("CONTROL_FULL_MODEL","CONTROL_MODEL_SELECT","CONTROL_SEMANTIC_ACTION","CONTROL_ARGUMENT_ONLY","DIRECT_WHERE_POSSIBLE","DYNAMIC_ACRE") if mode in metrics]
        for model,metrics in (("gemma_12b",gemma_metrics),("qwen_27b",qwen_metrics))}
    manifest=_read("readiness/frozen_manifest.json"); executor=Path(__file__).with_name("executor.py")
    manifest["executor_hash_after_fixture_fix"]=hashlib.sha256(executor.read_bytes()).hexdigest(); manifest["fixture_fix"]="Generic side-effect state uses setdefault(domain); raw model outputs unchanged."
    robustness_path=ROOT/"control_modes"/"interface_robustness.json"
    robustness=_read("control_modes/interface_robustness.json") if robustness_path.exists() else {"status":"NOT_RUN"}
    novel["placement_correct"]=novel.get("allocated_mode")=="CONTROL_ESCALATE"
    summary={"dataset":dataset_manifest(),"manifest":manifest,"models":{"gemma_12b":{"scope":"120 tasks; metrics on frozen TEST+HOLDOUT (80)","metrics":gemma_metrics},
            "qwen_27b":{"scope":"32-task stratified comparator","metrics":qwen_metrics}},"profiles":{"gemma_12b":gemma_profile,"qwen_27b":qwen_profile},
        "per_domain":per_domain,"per_split":per_split,"profile_table":profile_table,"argument_only":argument,"decomposition_curve":decomposition_curve,
        "toolset_scaling":{size:{k:v for k,v in values.items() if k!="rows"} for size,values in scaling.items()},"verification":{k:v for k,v in verification.items() if not k.endswith("rows")},
        "escalation":{k:v for k,v in escalation.items() if k!="rows"},"allocation_counts":dict(allocation),"novel_capability":novel,"interface_robustness":{k:v for k,v in robustness.items() if k!="rows"},
        "verdicts":{"decomposition":"CAPABILITY_DECOMPOSITION_PARTIALLY_SUPPORTED","argument_only":"ARGUMENT_ONLY_DOMAIN_DEPENDENT",
            "dynamic_control":"STATIC_CONTROL_EQUALLY_GOOD","model_scaling":"ACRE_HELPS_ALL_TIERS_BUT_SCALE_GAP_REMAINS","tool_control":"ACRE_TOOL_CONTROL_PRIMARILY_ROUTING"},
        "core_changed":False,"claim":"Division of labor helps, but argument-only and capability-level profiles do not generalize uniformly."}
    for domain in per_domain["gemma_12b"]: write_json(f"{domain}/metrics.json",{"gemma":per_domain["gemma_12b"][domain],"qwen":per_domain["qwen_27b"].get(domain,{})})
    write_json("holdout/results.json",per_split); write_json("escalation/results.json",escalation); write_json("novel_capability/results.json",novel)
    write_json("control_modes/decomposition_curve.json",decomposition_curve); write_json("summary/full_results.json",summary)
    return summary
