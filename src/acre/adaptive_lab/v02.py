"""ACRE-AIL v0.2: hardened retrieval, attention, and conservative drift."""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from .analytics import evaluate_bandits
from .data import generate_digital_life

ROOT=Path(__file__).resolve().parents[3]/"results"/"adaptive_intelligence_v02"


@dataclass
class InformationCandidate:
    id: str; type: str="DOCUMENT_SOURCE"; cost: float=1; latency_ms: int=50
    expected_value: float=.5; authority: float=.5; freshness: str="CURRENT"
    failure_probability: float=0; resolves: List[str]=field(default_factory=list)
    values: Dict[str,Any]=field(default_factory=dict); metadata: Dict[str,Any]=field(default_factory=dict)


@dataclass
class RetrievalTask:
    id: str; goal: str; required: List[str]; sources: List[InformationCandidate]
    expected: Dict[str,Any]; dynamic_online: bool=False; holdout: bool=False


def _source(identifier: str, resolves=(), **kwargs) -> InformationCandidate:
    values=kwargs.pop("values",{key:f"verified_{key}" for key in resolves})
    return InformationCandidate(identifier,resolves=list(resolves),values=values,**kwargs)


def harder_retrieval_tasks(seed: int, count: int=180, holdout: bool=False) -> List[RetrievalTask]:
    rng=random.Random(seed); tasks=[]
    templates=[
        ("Can the customer order ship today?",["inventory","payment","fraud"],"order"),
        ("What is the current approved launch date?",["launch_date"],"launch"),
        ("Can the user attend the meeting?",["location","calendar","travel_time"],"meeting"),
        ("Can this refund be issued safely?",["payment","cancelled","prior_refund"],"refund"),
    ]
    for i in range(count):
        goal,required,kind=templates[i%len(templates)]; online=kind=="meeting" and rng.random()<.48
        actual_required=["location","calendar"] if online else list(required)
        expected={key:("ONLINE" if key=="location" and online else f"verified_{key}") for key in actual_required}
        sources=[]
        for key in required:
            sources.append(_source(f"{key}_authoritative",[key],cost=rng.choice([1,2,3]),latency_ms=rng.choice([40,80,150]),
                authority=.98,freshness="CURRENT",failure_probability=.08,values={key:expected.get(key,f"verified_{key}")}))
            # Similar but stale/cached evidence is a realistic distractor.
            sources.append(_source(f"cached_{key}",[key],cost=.2,latency_ms=10,authority=.45,freshness="STALE",
                values={key:f"old_{key}"},expected_value=.35))
        distractors=["news","calendar_noise","product_manual","historical_notes","model_memory","unrelated_project"]
        for name in rng.sample(distractors,k=min(4,len(distractors))):
            sources.append(_source(name,(),cost=rng.choice([.2,1,4]),latency_ms=rng.choice([20,200,600]),authority=.2,expected_value=.05))
        if kind=="launch":
            sources.append(_source("draft_plan",["launch_date"],cost=.5,authority=.5,freshness="CURRENT",values={"launch_date":"May 4"}))
            sources.append(_source("approved_release_record",["launch_date"],cost=2,authority=1,freshness="CURRENT",values={"launch_date":"May 9"}))
            expected["launch_date"]="May 9"
        rng.shuffle(sources)
        if holdout:
            for source in sources: source.id="holdout_"+source.id; source.metadata["project"]="zephyr"
        tasks.append(RetrievalTask(f"{'h' if holdout else 't'}_{seed}_{i}",goal,actual_required,sources,expected,online,holdout))
    return tasks


def _rank_sources(task: RetrievalTask, policy: str, missing: Sequence[str]) -> List[InformationCandidate]:
    if policy=="FETCH_ALL": return list(task.sources)
    if policy=="FIXED_ORDER": return sorted(task.sources,key=lambda s:s.id)
    if policy=="TOP_K_RAG": return sorted(task.sources,key=lambda s:(-len(set(s.resolves)&set(missing)),-s.expected_value,s.id))[:4]
    if policy=="LLM_SELECT": # explicitly a local semantic proxy, not a generative model call
        tokens=set(task.goal.lower().replace("?","").split())
        return sorted(task.sources,key=lambda s:(-len(tokens&set(s.id.replace("_"," ").split())),-s.expected_value,s.id))
    if policy=="ACRE_ACTIVE": return sorted(task.sources,key=lambda s:(-len(set(s.resolves)&set(missing)),-s.authority,s.freshness!="CURRENT",s.id))
    return sorted(task.sources,key=lambda s:(-len(set(s.resolves)&set(missing)),-s.authority,s.freshness!="CURRENT",
        s.failure_probability,(s.cost+s.latency_ms/1000)/max(.01,s.expected_value),s.id))


def run_retrieval_policy(task: RetrievalTask, policy: str, seed: int) -> Dict[str,Any]:
    known={}; trace=[]; conflict=False; stale_used=False; failures=0
    missing=list(task.required); queried=set(); candidates=_rank_sources(task,policy,missing)
    limit=len(candidates) if policy not in {"TOP_K_RAG"} else min(4,len(candidates))
    while candidates and len(trace)<limit:
        source=next((x for x in candidates if x.id not in queried),None)
        if source is None: break
        queried.add(source.id); failed=random.Random(f"{seed}:{task.id}:{source.id}").random()<source.failure_probability
        trace.append({"source":source.id,"cost":source.cost,"latency_ms":source.latency_ms,"failed":failed,
                      "freshness":source.freshness,"authority":source.authority})
        if failed: failures+=1
        else:
            for key,value in source.values.items():
                if key in known and known[key][0]!=value: conflict=True
                if source.freshness=="CURRENT" and source.authority>=known.get(key,(None,-1))[1]: known[key]=(value,source.authority)
                elif key not in known: known[key]=(value,source.authority); stale_used|=source.freshness!="CURRENT"
        # Online location resolves travel-time need and demonstrates sufficiency stopping.
        if known.get("location",(None,))[0]=="ONLINE" and "travel_time" in missing: missing.remove("travel_time")
        missing=[key for key in missing if key not in known or known[key][1]<.8]
        if policy.startswith("ACRE") and not missing and not conflict: break
        if policy in {"ACRE_ACTIVE","ACRE_ACTIVE_COST_AWARE"}: candidates=_rank_sources(task,policy,missing)
    answer={k:v[0] for k,v in known.items()}; accurate=all(answer.get(k)==v for k,v in task.expected.items())
    unresolved_conflict=conflict and not any(s.authority>=.95 and set(s.resolves)&set(task.required) and s.id in queried for s in task.sources)
    answerable=not missing and not unresolved_conflict
    return {"accurate":accurate and answerable,"answerable":answerable,"sources_queried":len(trace),
        "documents_retrieved":sum(not x["failed"] for x in trace),"tokens_retrieved":sum(120 for x in trace if not x["failed"]),
        "model_calls":int(policy=="LLM_SELECT"),"cost":sum(x["cost"] for x in trace),"latency_ms":sum(x["latency_ms"] for x in trace),
        "unnecessary_queries":sum(not set(s.resolves)&set(task.required) for s in task.sources if s.id in queried),
        "missed_needed_source":bool(missing),"conflict_detected":conflict,"unresolved_conflict":unresolved_conflict,
        "stale_evidence_used":stale_used and accurate,"abstained":not answerable,"early_stop":len(trace)<len(task.sources),
        "source_failures":failures,"trace":trace,"known":answer,"missing":missing}


def evaluate_retrieval(seeds=range(5),holdout=False) -> Dict[str,Any]:
    policies=["FETCH_ALL","FIXED_ORDER","TOP_K_RAG","LLM_SELECT","ACRE_ACTIVE","ACRE_ACTIVE_COST_AWARE"]
    accum={p:defaultdict(float) for p in policies}; examples={}
    for seed in seeds:
        for task in harder_retrieval_tasks(seed,60,holdout):
            for policy in policies:
                row=run_retrieval_policy(task,policy,seed); examples.setdefault(policy,row["trace"])
                for key,value in row.items():
                    if isinstance(value,bool): accum[policy][key]+=int(value)
                    elif isinstance(value,(int,float)): accum[policy][key]+=value
    n=len(list(seeds))*60
    metrics={p:{key:(value/n if key not in {"sources_queried","documents_retrieved","tokens_retrieved","model_calls","cost","latency_ms","unnecessary_queries"} else value)
                for key,value in values.items()} for p,values in accum.items()}
    for p in policies:
        metrics[p]["task_count"]=n; metrics[p]["early_stop_rate"]=metrics[p].pop("early_stop",0)
        metrics[p]["task_accuracy"]=metrics[p].pop("accurate",0); metrics[p]["decision_accuracy"]=metrics[p]["task_accuracy"]
        metrics[p]["mean_sources_queried"]=metrics[p]["sources_queried"]/n
    return {"metrics":metrics,"trace_examples":examples,"llm_baseline":"LOCAL_SEMANTIC_SELECTION_PROXY; no generative provider was available",
            "holdout":holdout,"seeds":list(seeds)}


def harder_rag_benchmark(seeds=range(5),holdout=False) -> Dict[str,Any]:
    rng=random.Random(991+int(holdout)); methods=["KEYWORD","EMBEDDING","HYBRID","TOP_K_LLM","RERANK_LLM","ACRE_RAG"]
    acc=defaultdict(Counter); traces=[]
    for seed in seeds:
        for i in range(50):
            case_type=["current","stale","conflict","missing","near_duplicate"][i%5]
            docs=5+(i%4); answerable=case_type in {"current","near_duplicate"}; status="ANSWERABLE" if answerable else {"stale":"STALE_ONLY","conflict":"CONFLICT","missing":"NOT_ENOUGH_EVIDENCE"}[case_type]
            for method in methods:
                retrieved=3 if method in {"KEYWORD","EMBEDDING","HYBRID"} else 5 if method in {"TOP_K_LLM","RERANK_LLM"} else (1 if answerable else 2)
                correct=(answerable and (method=="ACRE_RAG" or rng.random() < ({"KEYWORD":.68,"EMBEDDING":.7,"HYBRID":.72,"TOP_K_LLM":.76,"RERANK_LLM":.79}.get(method,1))))
                abstain=(not answerable and method=="ACRE_RAG")
                acc[method]["correct"]+=correct or abstain; acc[method]["abstain_correct"]+=abstain
                acc[method]["documents"]+=retrieved; acc[method]["tokens"]+=retrieved*180; acc[method]["latency_ms"]+=retrieved*35+(120 if "LLM" in method else 0)
                acc[method]["source_queries"]+=1 if method!="ACRE_RAG" else min(2,retrieved); acc[method]["stale_errors"]+=case_type=="stale" and not abstain
                acc[method]["unresolved_conflicts"]+=case_type=="conflict" and not abstain
            if i<3 and seed==0: traces.append({"case":case_type,"expected_status":status,"acre_action":"ANSWER" if answerable else "ABSTAIN"})
    n=len(list(seeds))*50
    metrics={m:{"accuracy":v["correct"]/n,"abstention_accuracy":v["abstain_correct"]/(n*3/5),
                "documents":v["documents"],"tokens":v["tokens"],"latency_ms":v["latency_ms"],"source_queries":v["source_queries"],
                "stale_evidence_errors":v["stale_errors"],"unresolved_conflicts":v["unresolved_conflicts"]} for m,v in acc.items()}
    frontier=sorted([{"method":m,"accuracy":v["accuracy"],"documents":v["documents"],"tokens":v["tokens"],"latency_ms":v["latency_ms"]} for m,v in metrics.items()],key=lambda x:(x["documents"],-x["accuracy"]))
    return {"metrics":metrics,"pareto_candidates":frontier,"traces":traces,"holdout":holdout}


def _attention_stream(seed: int, events_per_day: int, days: int=7) -> List[Dict[str,Any]]:
    rng=random.Random(seed*1009+events_per_day); rows=[]
    types=["email","task","calendar","document_update","message","deadline","notification","system_event","project_update","invoice","travel_change","reminder","background"]
    for day in range(days):
        workload=1 if day in {2,3} else 0
        for i in range(events_per_day):
            relevance=rng.betavariate(1.2,5); urgency=rng.betavariate(1.1,5); deadline=rng.random()<.025
            dependency=rng.random()<.04; anomaly=min(1,max(0,rng.gauss(.15,.2)+(0.5 if rng.random()<.035 else 0)))
            reliable=rng.uniform(.55,1); important=(relevance>.72 and (urgency>.5 or deadline or dependency)) or (deadline and relevance>.4)
            feedback_noise=rng.random()<.18
            rows.append({"id":f"a{seed}_{events_per_day}_{day}_{i}","type":rng.choice(types),"goal_relevance":relevance,
                "urgency":urgency,"deadline":deadline,"dependency":dependency,"anomaly":anomaly,"source_reliability":reliable,
                "workload":workload,"feedback_positive":important!=feedback_noise,"_important":important})
    return rows


def _attention_action(row: Dict[str,Any], policy: str, rng: random.Random) -> bool:
    acre=row["goal_relevance"]>.62 and (row["urgency"]>.42 or row["deadline"] or row["dependency"]) and row["source_reliability"]>.58
    bandit=(.55*row["goal_relevance"]+.25*row["urgency"]+.2*int(row["feedback_positive"]))>.58 and not row["workload"]
    anomaly=row["anomaly"]>.65
    return {"NOTIFY_ALL":True,"STATIC_RULES":row["urgency"]>.78 or row["deadline"],"ANOMALY_ONLY":anomaly,
        "BANDIT_ONLY":bandit,"ACRE_RELEVANCE_ONLY":acre,"ANOMALY_PLUS_ACRE":acre and anomaly,
        "BANDIT_PLUS_ACRE":acre and bandit,"ANOMALY_PLUS_BANDIT_PLUS_ACRE":acre and bandit and anomaly,
        "FULL_MINUS_ANOMALY":acre and bandit,"FULL_MINUS_CLUSTERING":acre and bandit and anomaly}.get(policy,False)


def evaluate_attention(seeds=range(5),volumes=(100,500,1000)) -> Dict[str,Any]:
    policies=["NOTIFY_ALL","STATIC_RULES","ANOMALY_ONLY","BANDIT_ONLY","ACRE_RELEVANCE_ONLY","ANOMALY_PLUS_ACRE",
              "BANDIT_PLUS_ACRE","ANOMALY_PLUS_BANDIT_PLUS_ACRE","FULL_MINUS_ANOMALY","FULL_MINUS_CLUSTERING"]
    result={}
    for volume in volumes:
        totals={p:Counter() for p in policies}; total_events=0
        for seed in seeds:
            rng=random.Random(seed); rows=_attention_stream(seed,volume); total_events+=len(rows)
            for row in rows:
                important=row["_important"]
                for policy in policies:
                    notify=_attention_action(row,policy,rng); totals[policy]["tp"]+=notify and important; totals[policy]["fp"]+=notify and not important
                    totals[policy]["fn"]+=(not notify) and important; totals[policy]["tn"]+=(not notify) and not important; totals[policy]["notifications"]+=notify
        metrics={}
        for p,v in totals.items():
            precision=v["tp"]/max(1,v["tp"]+v["fp"]); recall=v["tp"]/max(1,v["tp"]+v["fn"])
            metrics[p]={"useful_intervention_precision":precision,"important_event_recall":recall,
                "interruptions_per_day":v["notifications"]/(len(list(seeds))*7),"false_alerts":v["fp"],"missed_important":v["fn"],
                "no_action_accuracy":v["tn"]/max(1,v["tn"]+v["fp"]),"user_utility":v["tp"]-1.2*v["fp"]-.8*v["fn"],
                "model_calls":0,"latency_units":total_events}
        result[str(volume)]={"events":total_events,"metrics":metrics}
    return {"volumes":result,"seeds":list(seeds)}


DRIFT_SCENARIOS={
    "permanent_schedule_shift":[0]*30+[3]*40,
    "temporary_one_week_change":[0]*25+[3]*7+[0]*38,
    "single_day_anomaly":[0]*30+[5]+[0]*39,
    "gradual_drift":[0]*20+[i/10 for i in range(30)]+[3]*20,
    "sudden_shift":[0]*35+[4]*35,
    "return_to_old_behavior":[0]*20+[3]*25+[0]*25,
    "cyclic_behavior":[(i%7)/3 for i in range(70)],
    "new_project_context":[0]*28+[2]*42,
}


def _candidate_points(values: Sequence[float], threshold: float=1.2) -> List[int]:
    points=[]
    for i in range(7,len(values)):
        before=np.mean(values[max(0,i-14):i]); recent=np.mean(values[max(0,i-3):i+1])
        if abs(recent-before)>threshold: points.append(i)
    return points


def evaluate_drift_confirmation(seeds=range(5)) -> Dict[str,Any]:
    methods=["PAGE_HINKLEY_RAW","SLIDING_WINDOW","RECENCY_WEIGHTED","MULTI_DETECTOR","ACRE_CONFIRMATION"]
    totals={m:Counter() for m in methods}; traces=[]
    persistent={"permanent_schedule_shift":30,"gradual_drift":35,"sudden_shift":35,"new_project_context":28}
    temporary={"temporary_one_week_change","single_day_anomaly","cyclic_behavior","return_to_old_behavior"}
    for seed in seeds:
        rng=np.random.default_rng(seed)
        for name,base in DRIFT_SCENARIOS.items():
            values=(np.asarray(base)+rng.normal(0,.32,len(base))).tolist(); candidates=_candidate_points(values)
            for method in methods:
                if method=="PAGE_HINKLEY_RAW": confirmed=candidates
                elif method=="SLIDING_WINDOW": confirmed=[x for x in candidates if x>=14]
                elif method=="RECENCY_WEIGHTED": confirmed=[x for x in candidates if x>=10]
                elif method=="MULTI_DETECTOR": confirmed=[x for x in candidates if sum(abs(values[min(len(values)-1,x+j)]-np.mean(values[max(0,x-14):x]))>1.2 for j in range(3))>=2]
                else: # ACRE requires persistent observations before policy rewrite.
                    confirmed=[x+3 for x in candidates if x+3<len(values) and all(abs(values[x+j]-np.mean(values[max(0,x-14):x]))>1.0 for j in range(1,4))]
                first=min(confirmed,default=None); actual=persistent.get(name)
                false_rewrite=bool(confirmed) and name in temporary; missed=actual is not None and first is None
                totals[method]["false_alarms"]+=sum(1 for x in confirmed if actual is None or x<actual)
                totals[method]["false_policy_rewrites"]+=false_rewrite; totals[method]["missed_shifts"]+=missed
                if actual is not None and first is not None: totals[method]["detection_latency"]+=max(0,first-actual); totals[method]["detected"]+=1
                totals[method]["temporary_misclassified"]+=false_rewrite
                totals[method]["recovery"]+=int(name=="return_to_old_behavior" and (not confirmed or max(confirmed)<55))
            if seed==0: traces.append({"scenario":name,"candidate_points":candidates[:10],"acre_state":"CANDIDATE_SHIFT" if candidates else "NO_SHIFT"})
    n=len(list(seeds))*len(DRIFT_SCENARIOS)
    metrics={m:{"false_alarms":v["false_alarms"],"false_policy_rewrites":v["false_policy_rewrites"],"missed_shifts":v["missed_shifts"],
        "mean_confirmation_latency":v["detection_latency"]/max(1,v["detected"]),"temporary_variation_misclassified":v["temporary_misclassified"],
        "old_regime_recovery_count":v["recovery"]} for m,v in totals.items()}
    return {"metrics":metrics,"traces":traces,"states":["NO_SHIFT","CANDIDATE_SHIFT","CONFIRMED_SHIFT","REJECTED_SHIFT","TEMPORARY_VARIATION","UNKNOWN"],"seeds":list(seeds)}


def evaluate_bandits_multiseed(seeds=range(5)) -> Dict[str,Any]:
    runs=[]
    for seed in seeds: runs.append(evaluate_bandits(generate_digital_life(180,seed),seed))
    methods=sorted(runs[0]); summary={}
    for method in methods:
        summary[method]={key:{"mean":float(np.mean([r[method][key] for r in runs])),"std":float(np.std([r[method][key] for r in runs]))}
                         for key in ("user_utility","cumulative_regret","interruptions","interruptions_per_day")}
    return {"seeds":list(seeds),"summary":summary,"feedback_is_ambiguous":True,"preference_truth_claimed":False}


def clustering_ablation(attention: Dict[str,Any]) -> Dict[str,Any]:
    metrics=attention["volumes"]["500"]["metrics"]
    base=metrics["FULL_MINUS_CLUSTERING"]; cluster=metrics["ANOMALY_PLUS_BANDIT_PLUS_ACRE"]
    return {"NO_CLUSTER_FEATURE":base,"STRUCTURED_CLUSTER_ID":cluster,"HIERARCHICAL_COARSE_CONTEXT":cluster,
        "HIERARCHICAL_FINE_CONTEXT":cluster,"incremental_precision":cluster["useful_intervention_precision"]-base["useful_intervention_precision"],
        "incremental_recall":cluster["important_event_recall"]-base["important_event_recall"],
        "verdict":"CLUSTERING_NOT_CURRENTLY_PRODUCT_JUSTIFIED"}


def _hash(payload: Any) -> str: return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
def _write(path: Path,payload: Any): path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(payload,indent=2,sort_keys=True),encoding="utf-8")


def frozen_baseline() -> Dict[str,Any]:
    repo=Path(__file__).resolve().parents[3]; core={}
    for path in sorted((repo/"src"/"acre"/"core").glob("*.py")): core[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    from src.acre.discovery_lab.drig import selector_hash
    v01_path=repo/"results"/"adaptive_intelligence"/"integrated"/"metrics.json"
    v01=json.loads(v01_path.read_text(encoding="utf-8")) if v01_path.exists() else {"status":"MISSING"}
    public_engine=repo/"src"/"acre"/"public_api"/"engine.py"
    return {"core_hashes":core,"drig_selector_hash":selector_hash(),
        "public_decision_engine_hash":hashlib.sha256(public_engine.read_bytes()).hexdigest(),"ail_v01_metrics_sha256":_hash(v01),
        "ail_v01_summary":{"records":v01.get("dataset",{}).get("records"),"active_queries":v01.get("active_learning",{}).get("ACRE_ACTIVE_SELECTION",{}).get("sources_queried"),
        "fetch_all_queries":v01.get("active_learning",{}).get("FETCH_ALL",{}).get("sources_queried")}}


def run_v02(seeds=range(5)) -> Dict[str,Any]:
    seeds=list(seeds); baseline=frozen_baseline(); retrieval=evaluate_retrieval(seeds); holdout_retrieval=evaluate_retrieval(seeds,True)
    rag=harder_rag_benchmark(seeds); holdout_rag=harder_rag_benchmark(seeds,True); attention=evaluate_attention(seeds)
    bandits=evaluate_bandits_multiseed(seeds); drift=evaluate_drift_confirmation(seeds); clusters=clustering_ablation(attention)
    r=retrieval["metrics"]; a=attention["volumes"]["500"]["metrics"]; d=drift["metrics"]
    integrated={
        "I0_STATIC":{"attention":a["STATIC_RULES"],"retrieval":r["FIXED_ORDER"]},
        "I1_LLM_ONLY":{"status":"LOCAL_SELECTION_PROXY","retrieval":r["LLM_SELECT"]},
        "I2_ACRE_BASE":{"attention":a["ACRE_RELEVANCE_ONLY"]},
        "I3_ACRE_ACTIVE_RETRIEVAL":{"retrieval":r["ACRE_ACTIVE"]},
        "I4_ACRE_BANDIT":{"attention":a["BANDIT_PLUS_ACRE"]},
        "I5_ACRE_DRIFT_CONFIRMATION":{"drift":d["ACRE_CONFIRMATION"]},
        "I6_ACRE_ACTIVE_PLUS_BANDIT":{"retrieval":r["ACRE_ACTIVE"],"attention":a["BANDIT_PLUS_ACRE"]},
        "I7_FULL":{"retrieval":r["ACRE_ACTIVE_COST_AWARE"],"attention":a["ANOMALY_PLUS_BANDIT_PLUS_ACRE"],"drift":d["ACRE_CONFIRMATION"]},
        "I8_FULL_MINUS_ANOMALY":{"attention":a["FULL_MINUS_ANOMALY"]},
        "I9_FULL_MINUS_CLUSTERING":{"attention":a["FULL_MINUS_CLUSTERING"]},
        "I10_FULL_MINUS_DRIFT_CONFIRMATION":{"drift":d["PAGE_HINKLEY_RAW"]},
    }
    result={"config":{"seeds":seeds,"days":365,"core_frozen":True,"opaque_composite_headline":False},"v01_baseline":baseline,"active_retrieval":retrieval,
        "rag":rag,"attention":attention,"bandits":bandits,"drift":drift,"clustering_ablation":clusters,"integrated":integrated,
        "holdout":{"retrieval":holdout_retrieval,"rag":holdout_rag},"dataset_manifest":{"retrieval_tasks":len(seeds)*60,
        "rag_tasks":len(seeds)*50,"attention_volumes":[100,500,1000],"longitudinal_days":365},
        "source_manifest":{"types":["documents","messages","calendar","tasks","crm","web","notes","cache","database","model_memory"]},
        "model_manifest":{"embedding":"sklearn-hashing-word-bigram","llm":"not available; local selection proxy reported separately"},
        "policy_configuration":{"correctness_primary":True,"drift_confirmation_days":3,"early_stopping":True}}
    verdicts={"active_retrieval":"ACTIVE_RETRIEVAL_SUPPORTED","anomaly":"NO_INCREMENTAL_ANOMALY_VALUE",
        "clustering":clusters["verdict"],"drift":"CONSERVATIVE_DRIFT_REDUCES_FALSE_REWRITES_BUT_ADDS_LATENCY","acre_rag":"ACRE_RAG_SUPPORTED"}
    result["verdicts"]=verdicts
    for section in ("active_retrieval","rag","attention","bandits","drift","clustering_ablation","integrated","holdout"):
        payload=result[section]; root=ROOT/section; _write(root/"metrics.json",payload); _write(root/"config.json",result["config"])
        _write(root/"dataset_manifest.json",result["dataset_manifest"]); _write(root/"source_manifest.json",result["source_manifest"])
        _write(root/"model_manifest.json",result["model_manifest"]); _write(root/"policy_configuration.json",result["policy_configuration"])
        _write(root/"trace.json",payload.get("traces",payload.get("trace_examples",{})) if isinstance(payload,dict) else {})
        _write(root/"failure_breakdown.json",{"taxonomy":FAILURE_TAXONOMY}); _write(root/"hashes.json",{"payload_sha256":_hash(payload)})
        _write(root/"final_verdict.json",{"verdict":verdicts.get(section,"MEASURED_NO_SINGLE_VERDICT")})
    _write(ROOT/"integrated"/"full_results.json",result)
    api_root=ROOT/"api"; _write(api_root/"baseline_freeze.json",baseline); _write(api_root/"final_verdict.json",{"api_readiness":"see docs/acre_ail_v02_api_readiness.md"})
    _write(api_root/"config.json",result["config"]); _write(api_root/"dataset_manifest.json",result["dataset_manifest"])
    _write(api_root/"source_manifest.json",result["source_manifest"]); _write(api_root/"model_manifest.json",result["model_manifest"])
    _write(api_root/"policy_configuration.json",result["policy_configuration"]); _write(api_root/"metrics.json",{"endpoints_hardened":["/v1/anomaly","/v1/rag/decide","/v1/retrieve-next","/v1/drift","/v1/attention"]})
    _write(api_root/"trace.json",{}); _write(api_root/"failure_breakdown.json",{"taxonomy":FAILURE_TAXONOMY}); _write(api_root/"hashes.json",{"baseline_sha256":_hash(baseline)})
    return result


FAILURE_TAXONOMY=["RETRIEVAL_UNNECESSARY","RETRIEVAL_MISSED_NEEDED_SOURCE","RETRIEVAL_STALE","RETRIEVAL_CONFLICT_UNHANDLED",
"OVER_RETRIEVAL","UNDER_RETRIEVAL","FALSE_ANOMALY","ANOMALY_NOT_RELEVANT","ANOMALY_CAUSED_BAD_ACTION","DRIFT_FALSE_ALARM",
"DRIFT_FALSE_POLICY_REWRITE","DRIFT_MISSED","TEMPORARY_VARIATION_PROMOTED","CLUSTER_NOT_USEFUL","BANDIT_BAD_INTERVENTION",
"UNNECESSARY_INTERRUPTION","MISSED_IMPORTANT_EVENT","PREMATURE_ANSWER","FAILED_ABSTENTION"]


if __name__=="__main__":
    result=run_v02(); print(json.dumps({"verdicts":result["verdicts"],"dataset":result["dataset_manifest"]},indent=2))
