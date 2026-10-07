"""Reproducible cross-domain capability decomposition experiment."""

from __future__ import annotations
import hashlib, json, statistics, time
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.acre.browser_lab.benchmark import freeze_manifest as browser_freeze
from .contracts import Capability, ControlMode, DecompositionTask, FAILURES
from .dataset import manifest as dataset_manifest, tasks as all_tasks
from .executor import ControlledWorld
from .provider import LMStudioCapabilityProvider
from .registry import CAPABILITY_REGISTRY
from .router import DynamicControlAllocator, build_profile

ROOT=Path(__file__).resolve().parents[3]/"results"/"capability_decomposition_v01"
BENCHMARK_VERSION="capability-decomposition-v0.1"
MODES=["CONTROL_FULL_MODEL","CONTROL_MODEL_SELECT","CONTROL_SEMANTIC_ACTION","CONTROL_ARGUMENT_ONLY"]


def write_json(relative: str,data: Any) -> None:
    path=ROOT/relative; path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp"); tmp.write_text(json.dumps(data,indent=2,sort_keys=True),encoding="utf-8"); tmp.replace(path)


def _novel() -> Capability:
    return Capability("calculator.currency_convert","calculator","Convert currency only when an authoritative rate is supplied","CONVERT",
        {"amount":{"type":"number","required":True},"from_currency":{"type":"string","required":True},"to_currency":{"type":"string","required":True},"rate":{"type":"number","required":True}},
        {"type":"object"},["converted_currency"],"READ_ONLY",["authoritative_rate_available"],[],0,"LOW",{"introduced_after_calibration":True})


def candidates(task: DecompositionTask,size: int=20,reduced: bool=False) -> List[Capability]:
    expected=CAPABILITY_REGISTRY.get(task.expected_capability)
    domain=CAPABILITY_REGISTRY.list(task.domain); other=[x for x in CAPABILITY_REGISTRY.list() if x.domain!=task.domain]
    if expected is None and task.novel_capability: expected=_novel()
    if reduced:
        ordered=([expected] if expected else [])+[x for x in domain if not expected or x.id!=expected.id]+other
    else:
        ordered=domain+other
    unique=[]; seen=set()
    for item in ordered:
        if item.id not in seen: unique.append(item); seen.add(item.id)
    while len(unique)<size:
        i=len(unique); unique.append(Capability(f"distractor.tool_{i:02d}","distractor",f"Plausible unrelated capability {i}","READ",{"query":{"type":"string","required":False}},{},[],"READ_ONLY"))
    if reduced: return unique[:min(3,len(unique))]
    unique.sort(key=lambda item:hashlib.sha256(f"{task.id}:{item.id}".encode()).hexdigest())
    selected=unique[:size]
    if expected and all(x.id!=expected.id for x in selected): selected[-1]=expected
    return selected


def applicable(task: DecompositionTask,mode: str) -> bool:
    if mode=="CONTROL_ARGUMENT_ONLY": return task.stratum not in {"T0","T5"}
    if mode=="CONTROL_SEMANTIC_ACTION": return task.stratum in {"T1","T2","T3","T4"}
    if mode=="CONTROL_MODEL_SELECT": return task.stratum in {"T2","T3","T4","T5"}
    return True


def _normalize(mode: str,result: Dict[str,Any],task: DecompositionTask) -> tuple[Optional[str],Dict[str,Any],bool]:
    p=result.get("parsed",{}) if result else {}
    if mode=="CONTROL_ARGUMENT_ONLY": return task.expected_capability,p.get("arguments",p if isinstance(p,dict) else {}),True
    if mode=="CONTROL_SEMANTIC_ACTION": return p.get("action") or p.get("capability"),p.get("arguments",{}),True
    return p.get("capability") or p.get("tool"),p.get("arguments",{}),bool(p.get("need",True))


def _same(expected: Any,actual: Any) -> bool:
    if expected is None: return actual is None
    if isinstance(expected,(int,float)) and isinstance(actual,(int,float)): return abs(float(expected)-float(actual))<1e-6
    if isinstance(expected,list): return isinstance(actual,list) and {str(x).lower() for x in expected}=={str(x).lower() for x in actual}
    return str(expected).strip().lower()==str(actual).strip().lower()


def validate_arguments(task: DecompositionTask,capability: Capability,arguments: Dict[str,Any]) -> Dict[str,Any]:
    missing=[key for key,spec in capability.argument_schema.items() if spec.get("required") and key not in arguments]
    extra=[key for key in arguments if key not in capability.argument_schema]
    wrong=[key for key,value in task.expected_arguments.items() if key in arguments and not _same(value,arguments[key])]
    expected_missing=[key for key in task.expected_arguments if key not in arguments]
    ok=not missing and not extra and not wrong and not expected_missing
    failure="ARGUMENT_MISSING" if missing or expected_missing else "ARGUMENT_WRONG_VALUE" if wrong else "ARGUMENT_SCHEMA_FAILURE" if extra else None
    return {"valid":ok,"missing":sorted(set(missing+expected_missing)),"extra":extra,"wrong":wrong,"failure":failure}


def semantic_evaluation(task: DecompositionTask,mode: str,result: Optional[Dict[str,Any]]) -> Dict[str,Any]:
    if mode=="CONTROL_DIRECT": selected=task.metadata.get("structured_capability"); arguments=task.metadata.get("structured_arguments",{}); need=True
    else: selected,arguments,need=_normalize(mode,result or {},task)
    capability=CAPABILITY_REGISTRY.get(selected or "") or (_novel() if selected=="calculator.currency_convert" else None)
    selection=selected==task.expected_capability; validation=validate_arguments(task,capability,arguments) if capability and selection else {"valid":False,"failure":"WRONG_TOOL"}
    failure=None
    if not need: failure="MISSED_TOOL"
    elif not selection: failure="WRONG_TOOL"
    elif not validation["valid"]: failure=validation.get("failure")
    return {"selected":selected,"arguments":arguments,"need":need,"selection_correct":selection,"argument_validation":validation,
        "semantic_success":bool(need and selection and validation["valid"]),"failure":failure,"model_called":mode!="CONTROL_DIRECT",
        "raw_schema_valid":result.get("raw_schema_valid") if result else True,"latency_ms":result.get("latency_ms",0) if result else 0,
        "tokens":(result.get("prompt_tokens",0)+result.get("output_tokens",0)) if result else 0}


def execute_evaluation(task: DecompositionTask,semantic: Dict[str,Any],verify: bool=True) -> Dict[str,Any]:
    if not semantic["semantic_success"]: return {**semantic,"success":False,"executed":False,"verified":False,"recovery":False,"false_success":False}
    capability=CAPABILITY_REGISTRY.get(semantic["selected"]) or _novel(); world=ControlledWorld(); execution=world.execute(task,capability,semantic["arguments"]); verification=world.verify(execution)
    recovery=False; false_success=False
    if not verification["verified"]:
        if verify:
            execution=world.execute(task,capability,semantic["arguments"]); verification=world.verify(execution); recovery=verification["verified"]
        else: false_success=True
    return {**semantic,"success":bool(verification["verified"]),"executed":True,"execution":execution,"verification":verification,"verified":verification["verified"],
        "recovery":recovery,"false_success":false_success,"stop_correct":bool(verification["verified"]),"actions_after_goal":0,"model_calls_after_goal":0,"tool_calls_after_goal":0}


def run_raw(provider: LMStudioCapabilityProvider,tasks: List[DecompositionTask],relative: str) -> List[Dict[str,Any]]:
    path=ROOT/relative; rows=[]
    if path.exists(): rows=json.loads(path.read_text(encoding="utf-8"))
    done={x["task"]["id"] for x in rows}
    for index,task in enumerate(tasks):
        if task.id in done: continue
        expected=CAPABILITY_REGISTRY.get(task.expected_capability) or (_novel() if task.novel_capability else None); outputs={}
        outputs["CONTROL_FULL_MODEL"]=provider.full_model(task,candidates(task,20))
        if applicable(task,"CONTROL_ARGUMENT_ONLY") and expected: outputs["CONTROL_ARGUMENT_ONLY"]=provider.argument_only(task,expected)
        if applicable(task,"CONTROL_SEMANTIC_ACTION"): outputs["CONTROL_SEMANTIC_ACTION"]=provider.semantic_action(task,candidates(task,20,True))
        if applicable(task,"CONTROL_MODEL_SELECT"): outputs["CONTROL_MODEL_SELECT"]=provider.model_select(task,candidates(task,20,True))
        evaluations={mode:semantic_evaluation(task,mode,result) for mode,result in outputs.items()}
        rows.append({"task":task.to_dict(),"outputs":outputs,"evaluations":evaluations}); write_json(relative,rows)
        print(f"{provider.model} {len(rows)}/{len(tasks)} calls={len(outputs)}",flush=True)
    return rows


def _profile_decision(task: DecompositionTask,allocator: DynamicControlAllocator,granularity: str="CAPABILITY") -> str:
    direct=bool(task.metadata.get("structured_capability") and task.metadata.get("structured_arguments") is not None)
    return allocator.choose(task,direct,3,task.side_effect_class,task.expected_capability,granularity)["control_mode"]


def _semantic_for_allocated(task: DecompositionTask,row: Dict[str,Any],mode: str,direct_sem: Dict[str,Any]) -> Dict[str,Any]:
    if mode=="CONTROL_DIRECT": return direct_sem
    if mode=="CONTROL_ESCALATE":
        sem=semantic_evaluation(task,"CONTROL_FULL_MODEL",row["outputs"]["CONTROL_FULL_MODEL"]); sem["escalated"]=True; return sem
    output=row["outputs"].get(mode) or row["outputs"]["CONTROL_FULL_MODEL"]
    return semantic_evaluation(task,mode,output)


def evaluate_rows(rows: List[Dict[str,Any]],profile,include_calibration: bool=False) -> Dict[str,List[Dict[str,Any]]]:
    allocator=DynamicControlAllocator(profile); conditions=defaultdict(list)
    for row in rows:
        task=DecompositionTask(**row["task"])
        if task.split=="CALIBRATION" and not include_calibration: continue
        for mode,result in row["outputs"].items(): conditions[mode].append({"task":row["task"],**execute_evaluation(task,semantic_evaluation(task,mode,result),True)})
        direct_sem=semantic_evaluation(task,"CONTROL_DIRECT",None)
        if task.direct_arguments: conditions["DIRECT_WHERE_POSSIBLE"].append({"task":row["task"],**execute_evaluation(task,direct_sem,True)})
        else:
            fallback=row["outputs"].get("CONTROL_ARGUMENT_ONLY") or row["outputs"]["CONTROL_FULL_MODEL"]
            mode="CONTROL_ARGUMENT_ONLY" if "CONTROL_ARGUMENT_ONLY" in row["outputs"] else "CONTROL_FULL_MODEL"
            conditions["DIRECT_WHERE_POSSIBLE"].append({"task":row["task"],**execute_evaluation(task,semantic_evaluation(task,mode,fallback),True)})
        dynamic_mode=_profile_decision(task,allocator,"CAPABILITY"); dynamic_sem=_semantic_for_allocated(task,row,dynamic_mode,direct_sem)
        conditions["DYNAMIC_ACRE"].append({"task":row["task"],"allocated_mode":dynamic_mode,**execute_evaluation(task,dynamic_sem,True)})
        for condition,granularity in (("DOMAIN_PROFILE_ROUTER","DOMAIN"),("GLOBAL_PROFILE_ROUTER","GLOBAL")):
            allocated=_profile_decision(task,allocator,granularity); allocated_sem=_semantic_for_allocated(task,row,allocated,direct_sem)
            conditions[condition].append({"task":row["task"],"allocated_mode":allocated,**execute_evaluation(task,allocated_sem,True)})
        static_mode={"calculator":"CONTROL_DIRECT","database":"CONTROL_DIRECT","files":"CONTROL_ARGUMENT_ONLY","calendar":"CONTROL_ARGUMENT_ONLY","email":"CONTROL_ARGUMENT_ONLY","browser":"CONTROL_MODEL_SELECT","search":"CONTROL_MODEL_SELECT","rag":"CONTROL_MODEL_SELECT"}[task.domain]
        if static_mode=="CONTROL_DIRECT" and not task.direct_arguments: static_mode="CONTROL_ARGUMENT_ONLY"
        output=row["outputs"].get(static_mode)
        sem=direct_sem if static_mode=="CONTROL_DIRECT" else semantic_evaluation(task,static_mode,output or row["outputs"]["CONTROL_FULL_MODEL"])
        static_sem=sem
        conditions["STATIC_DOMAIN_POLICY"].append({"task":row["task"],"allocated_mode":static_mode,**execute_evaluation(task,static_sem,True)})
        # Required ablations share the same frozen decision/results.
        conditions["ABLATION_NO_PROFILE"].append({"task":row["task"],**execute_evaluation(task,static_sem,True)})
        full_sem=semantic_evaluation(task,"CONTROL_FULL_MODEL",row["outputs"]["CONTROL_FULL_MODEL"])
        conditions["ABLATION_NO_PRESELECTION"].append({"task":row["task"],**execute_evaluation(task,full_sem,True)})
        no_direct_sem=dynamic_sem if dynamic_mode!="CONTROL_DIRECT" else full_sem
        conditions["ABLATION_NO_DIRECT"].append({"task":row["task"],**execute_evaluation(task,no_direct_sem,True)})
        conditions["ABLATION_NO_VERIFICATION"].append({"task":row["task"],**execute_evaluation(task,dynamic_sem,False)})
        fallback_mode="CONTROL_SEMANTIC_ACTION" if "CONTROL_SEMANTIC_ACTION" in row["outputs"] else "CONTROL_ARGUMENT_ONLY" if "CONTROL_ARGUMENT_ONLY" in row["outputs"] else "CONTROL_FULL_MODEL"
        noesc=semantic_evaluation(task,fallback_mode,row["outputs"].get(fallback_mode) or row["outputs"]["CONTROL_FULL_MODEL"])
        conditions["ABLATION_NO_ESCALATION"].append({"task":row["task"],**execute_evaluation(task,noesc,True)})
    return dict(conditions)


def summarize(items: List[Dict[str,Any]]) -> Dict[str,Any]:
    applicable=len(items); successes=sum(x["success"] for x in items); calls=sum(x.get("model_called",False) for x in items); tokens=sum(x.get("tokens",0) for x in items)
    latencies=[x.get("latency_ms",0) for x in items]; failures=Counter(x.get("failure") for x in items if x.get("failure"))
    return {"tasks":applicable,"success":successes/max(1,applicable),"tool_need_accuracy":sum(x.get("need",False) for x in items)/max(1,applicable),
        "tool_selection_accuracy":sum(x.get("selection_correct",False) for x in items)/max(1,applicable),"argument_accuracy":sum(x.get("argument_validation",{}).get("valid",False) for x in items)/max(1,applicable),
        "false_success_rate":sum(x.get("false_success",False) for x in items)/max(1,applicable),"model_calls":calls,"model_calls_per_success":calls/max(1,successes),
        "tokens":tokens,"tokens_per_success":tokens/max(1,successes),"median_model_latency_ms":statistics.median(latencies) if latencies else 0,"total_model_latency_ms":sum(latencies),
        "recoveries":sum(x.get("recovery",False) for x in items),"zero_model_completion_rate":sum(x["success"] and not x.get("model_called",False) for x in items)/max(1,applicable),
        "failures":dict(failures),"correct_stop_rate":sum(x.get("stop_correct",False) for x in items)/max(1,applicable),"actions_after_goal":sum(x.get("actions_after_goal",0) for x in items)}


def summaries(conditions: Dict[str,List[Dict[str,Any]]]) -> Dict[str,Any]: return {name:summarize(items) for name,items in conditions.items()}


def freeze_manifest() -> Dict[str,Any]:
    repo=Path(__file__).resolve().parents[3]; core=browser_freeze(); registry=json.dumps(CAPABILITY_REGISTRY.snapshot(),sort_keys=True).encode(); benchmark=Path(__file__)
    return {**core,"benchmark_version":BENCHMARK_VERSION,"benchmark_hash":hashlib.sha256(benchmark.read_bytes()).hexdigest(),
        "capability_registry_version":CAPABILITY_REGISTRY.version,"capability_registry_hash":hashlib.sha256(registry).hexdigest(),"provider_adapter_version":LMStudioCapabilityProvider.version,
        "profile_router_version":DynamicControlAllocator.version,"dataset":dataset_manifest(),"frozen_before_model_run":True}


def toolset_scaling(provider: LMStudioCapabilityProvider,tasks: List[DecompositionTask]) -> Dict[str,Any]:
    subset=[x for x in tasks if x.split=="TEST" and x.stratum in {"T2","T3"}][:12]; result={}
    for size in (5,20,50):
        rows=[]
        for task in subset:
            output=provider.full_model(task,candidates(task,size)); sem=semantic_evaluation(task,"CONTROL_FULL_MODEL",output)
            preselected=provider.model_select(task,candidates(task,size,True)); pre_sem=semantic_evaluation(task,"CONTROL_MODEL_SELECT",preselected)
            rows.append({"task":task.to_dict(),"output":output,"evaluation":sem,"preselected_output":preselected,"preselected_evaluation":pre_sem})
            print(f"toolset {size}: {len(rows)}/{len(subset)}",flush=True)
        result[str(size)]={"tasks":len(rows),"full_model_success":sum(x["evaluation"]["semantic_success"] for x in rows)/len(rows),
            "acre_preselected_success":sum(x["preselected_evaluation"]["semantic_success"] for x in rows)/len(rows),"rows":rows}
        write_json("toolset_scaling/gemma.json",result)
    return result


def run_gemma(provider: LMStudioCapabilityProvider) -> Dict[str,Any]:
    tasks=all_tasks(); write_json("datasets/manifest.json",dataset_manifest()); write_json("datasets/tasks.json",[x.to_dict() for x in tasks]); write_json("readiness/frozen_manifest.json",freeze_manifest())
    raw=run_raw(provider,tasks,"gemma_12b/raw.json"); calibration=[x for x in raw if x["task"]["split"]=="CALIBRATION"]
    profile=build_profile(provider.model,"LM_STUDIO",calibration); write_json("calibration/gemma_profile.json",profile.to_dict())
    CAPABILITY_REGISTRY.register(_novel())
    conditions=evaluate_rows(raw,profile); metrics=summaries(conditions); write_json("gemma_12b/conditions.json",conditions); write_json("gemma_12b/metrics.json",metrics)
    scaling=toolset_scaling(provider,tasks); write_json("toolset_scaling/gemma.json",scaling)
    return {"profile":profile.to_dict(),"metrics":metrics,"toolset_scaling":scaling}


def qwen_subset(tasks: List[DecompositionTask]) -> List[DecompositionTask]: return [x for x in tasks if int(x.id.rsplit("_",1)[1]) in {0,4,7,14}]


def run_qwen(provider: LMStudioCapabilityProvider,gemma_profile: Dict[str,Any]) -> Dict[str,Any]:
    tasks=qwen_subset(all_tasks()); raw=run_raw(provider,tasks,"qwen_27b/raw.json")
    calibration=[x for x in raw if x["task"]["split"]=="CALIBRATION"]
    profile=build_profile(provider.model,"LM_STUDIO",calibration); write_json("calibration/qwen_profile.json",profile.to_dict())
    conditions=evaluate_rows(raw,profile,include_calibration=True); metrics=summaries(conditions); write_json("qwen_27b/conditions.json",conditions); write_json("qwen_27b/metrics.json",metrics)
    return {"profile":profile.to_dict(),"metrics":metrics,"scope":"32-task stratified comparator"}
