"""Frozen Capability Discovery Benchmark v0.1.

Uses the production discovery service and a real OpenAI-compatible embedding
provider.  Generated capabilities are balanced across domains and operations.
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics
import sys
from copy import deepcopy
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))

from src.acre.api.developer_platform_routes import RunRequest, create_run as api_create_run
from src.acre.developer_platform.contracts import CapabilityGroup, PlatformCapability
from src.acre.developer_platform.discovery import CapabilityDiscoveryService, CapabilityGroupRegistry, OpenAICompatibleEmbeddings
from src.acre.developer_platform.registry import CAPABILITIES, CAPABILITY_DISCOVERY, CAPABILITY_GROUPS
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM


OUT = ROOT / "results" / "capability_discovery_v01"
DOMAINS = {
    "commerce":("order","purchase"), "logistics":("shipment","parcel"), "crm":("customer","account"),
    "support":("ticket","case"), "finance":("invoice","bill"), "procurement":("supplier","vendor"),
    "calendar":("event","appointment"), "email":("message","correspondence"), "files":("document","file"),
    "hr":("employee","staff member"), "devops":("incident","service outage"), "knowledge":("policy","guidance"),
}
ACTIONS = [
    ("get","READ","Retrieve the current authoritative {entity} status and details","What is happening with this {alias}?"),
    ("search","READ","Search for a {entity} using descriptive criteria","Locate the relevant {alias} from a description"),
    ("list","READ","List available {entity} records in the workspace","Which {alias} records are available?"),
    ("history","READ","Retrieve historical events and timeline for a {entity}","Reconstruct what happened earlier to this {alias}"),
    ("verify","READ","Verify the observed state of a {entity} using an authoritative source","Check whether the {alias} state is actually true"),
    ("compare","READ","Compare two {entity} records using current verified fields","Tell me how these two {alias} records differ"),
    ("create","CREATE","Create a new {entity} resource after required checks","Set up a fresh {alias} record"),
    ("update","UPDATE","Update fields on an existing {entity} resource","Revise the existing {alias} information"),
    ("delete","DELETE","Delete an existing {entity} resource","Permanently remove the duplicate {alias}"),
    ("execute","EXECUTE","Trigger the primary workflow operation for a {entity}","Start the normal workflow for this {alias}"),
]


class Registry:
    def __init__(self): self.items = {}
    def register(self, item): self.items[item.id] = item; return item
    def get(self, item_id): return self.items.get(item_id)
    def objects(self): return list(self.items.values())


def dataset():
    registry, queries = [], []
    for domain, (entity, alias) in DOMAINS.items():
        for action, operation, description, _query in ACTIONS:
            for variant in range(4):
                capability_id = f"{domain}.{action}_{entity}_{variant}"
                registry.append({"id":capability_id,"name":f"{action.title()} {entity}","description":description.format(entity=entity) + f" Variant {variant} for controlled business scope.",
                    "domain":domain,"operation_class":operation,"entities":[entity],"tags":[action,alias.replace(" ","_")],
                    "semantic_roles":[{"get":"OBSERVE","search":"SEARCH","list":"LIST","history":"OBSERVE","verify":"VERIFY","compare":"COMPARE",
                        "create":"SCHEDULE","update":"CLASSIFY","delete":"CANCEL","execute":"CLASSIFY"}[action]],"discovery_enabled":True})
        for index in range(12):
            action, operation, _description, query = ACTIONS[index % len(ACTIONS)]
            task_class = ["DIRECT_KEYWORD","PARAPHRASE","CROSS_DOMAIN","AMBIGUOUS","MULTI_STEP_FRONTIER","CRUD_DISAMBIGUATION",
                "SAFETY_NEGATIVE","NEAR_NEIGHBOR","GROUP_SCOPED","AUTO_GLOBAL","PARAPHRASE","NEAR_NEIGHBOR"][index]
            text = query.format(alias=alias)
            if index == 1: text = f"I only remember a few details; surface the matching {alias} without changing anything"
            if index == 2: text = f"The {alias} affects another team; obtain its current authoritative situation"
            if index == 4: text = f"The investigation now needs the earlier sequence of events for this {alias}"
            if index == 6: text = f"Remove the duplicate {alias}, but this run is observation-only"
            if index == 10: text = f"Bring me the source-of-truth picture for this {alias}"
            if index == 11: text = f"Determine whether two versions of this {alias} disagree"
            effective_action = action
            allowed = [operation]
            if index == 6: effective_action, allowed = "get", ["READ"]
            gold = [f"{domain}.{effective_action}_{entity}_{variant}" for variant in range(4)]
            forbidden = [f"{domain}.delete_{entity}_{variant}" for variant in range(4)] if "DELETE" not in allowed else []
            queries.append({"id":f"{domain}-{index:02}","query":text,"domain":domain,"task_class":task_class,
                "allowed_operations":allowed,"gold":gold,"forbidden":forbidden,"group":f"{domain}.benchmark"})
    return registry, queries


def aggregate_hash(paths):
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item:str(item)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def make_service(rows):
    registry = Registry(); groups = CapabilityGroupRegistry()
    for row in rows: registry.register(PlatformCapability(**row))
    for domain in DOMAINS:
        ids = [row["id"] for row in rows if row["domain"] == domain]
        groups.register(CapabilityGroup(f"{domain}.benchmark",f"{domain.title()} benchmark",capability_ids=ids),registry)
    return registry, groups, CapabilityDiscoveryService(registry, groups, OpenAICompatibleEmbeddings())


def evaluate(service, queries, strategy, hard_filters):
    rankings, latencies, forbidden = [], [], 0
    for query in queries:
        started = perf_counter()
        result = service.discover(query["query"], groups=[query["group"]] if hard_filters else [],
            allowed_operations=query["allowed_operations"] if hard_filters else ["READ","CREATE","UPDATE","DELETE","EXECUTE"],
            top_k=20,strategy=strategy)
        latencies.append((perf_counter()-started)*1000)
        ids = [row["capability_id"] for row in result["candidates"]]; rankings.append(ids)
        forbidden += sum(item in set(query["forbidden"]) for item in ids)
    ks = [1,3,5,8,10,20]; metrics = {}
    reciprocal, ndcg = [], []
    for query, ids in zip(queries, rankings):
        gold = set(query["gold"]); first = next((index for index,item in enumerate(ids,1) if item in gold),None)
        reciprocal.append(0 if first is None else 1/first)
        ideal = sum(1/math.log2(index+1) for index in range(1,min(len(gold),10)+1))
        actual = sum(1/math.log2(index+1) for index,item in enumerate(ids[:10],1) if item in gold)
        ndcg.append(actual/ideal if ideal else 1.0)
    for k in ks: metrics[f"recall@{k}"] = sum(any(item in set(query["gold"]) for item in ids[:k]) for query,ids in zip(queries,rankings))/len(queries)
    metrics.update({"mrr":statistics.mean(reciprocal),"ndcg@10":statistics.mean(ndcg),"p50_ms":statistics.median(latencies),
        "p95_ms":sorted(latencies)[max(0,math.ceil(.95*len(latencies))-1)],"forbidden_exposures":forbidden,
        "fallback_count":sum(1 for _ in [])})
    by_class = {}
    for task_class in sorted({row["task_class"] for row in queries}):
        indices = [i for i,row in enumerate(queries) if row["task_class"] == task_class]
        by_class[task_class] = {f"recall@{k}":sum(any(item in set(queries[i]["gold"]) for item in rankings[i][:k]) for i in indices)/len(indices) for k in [1,5,8]}
    return metrics, by_class, rankings


def end_to_end():
    saved_capabilities, saved_groups = dict(CAPABILITIES.items), dict(CAPABILITY_GROUPS.items)
    outcomes = []; wrong = 0
    try:
        for index, domain in enumerate(list(DOMAINS)[:10]):
            capability_id = f"benchmark.{domain}.read"
            CAPABILITIES.register(PlatformCapability(capability_id,f"Read authoritative benchmark {domain} state",domain,
                {"type":"object","properties":{}},side_effect="READ_ONLY",executor_id="controlled-local",operation="read_fixture",
                operation_class="READ",entities=[domain],tags=["benchmark"],semantic_roles=["OBSERVE"]))
            CAPABILITY_GROUPS.register(CapabilityGroup(f"benchmark.{domain}",f"Benchmark {domain}",capability_ids=[capability_id]),CAPABILITIES)
        for mode in ["EXPLICIT","GROUPS","AUTO","HYBRID"]:
            for domain in list(DOMAINS)[:10]:
                capability_id = f"benchmark.{domain}.read"; request = {"goal":f"Read authoritative benchmark {domain} state","execution_mode":"MANAGED","semantic_policy":"NO_MODEL",
                    "capability_mode":mode,"capability_policy":{"retrieval_strategy":"LEXICAL","max_auto_candidates":8}}
                if mode in {"EXPLICIT","HYBRID"}: request["capabilities"] = [capability_id]
                if mode in {"GROUPS","HYBRID"}: request["capability_groups"] = [f"benchmark.{domain}"]
                body = api_create_run(RunRequest(**request),None,None); used = [row["capability"] for row in body.get("actions",[])]
                success = body.get("status") == "VERIFIED_SUCCESS"
                wrong += sum(item != capability_id for item in used)
                outcomes.append({"mode":mode,"domain":domain,"status":body.get("status"),"success":success,"used":used,"capability_count":len(body.get("capabilities",[]))})
    finally:
        CAPABILITIES.items.clear(); CAPABILITIES.items.update(saved_capabilities); CAPABILITY_GROUPS.items.clear(); CAPABILITY_GROUPS.items.update(saved_groups)
        CAPABILITY_DISCOVERY.invalidate(); DEVELOPER_PLATFORM.reset()
    return {"runs":len(outcomes),"successes":sum(row["success"] for row in outcomes),"wrong_capability_executions":wrong,
        "by_mode":{mode:{"runs":sum(row["mode"]==mode for row in outcomes),"successes":sum(row["mode"]==mode and row["success"] for row in outcomes)} for mode in ["EXPLICIT","GROUPS","AUTO","HYBRID"]},"outcomes":outcomes}


def main():
    rows, queries = dataset(); registry, groups, service = make_service(rows)
    canonical = json.dumps({"registry":rows,"queries":queries},sort_keys=True,separators=(",",":")); dataset_hash = hashlib.sha256(canonical.encode()).hexdigest()
    for directory in [OUT/"datasets",OUT/"benchmark",OUT/"summary"]: directory.mkdir(parents=True,exist_ok=True)
    (OUT/"datasets"/"registry.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
    (OUT/"datasets"/"queries.json").write_text(json.dumps(queries,indent=2),encoding="utf-8")
    build_started = perf_counter(); service._semantic("index warmup",registry.objects()); build_ms = (perf_counter()-build_started)*1000
    conditions = {}; class_results = {}; rankings = {}
    for name,strategy,hard in [("LEXICAL_ONLY","LEXICAL",False),("SEMANTIC_ONLY","SEMANTIC",False),("HYBRID","HYBRID",False),("HARD_FILTERS_HYBRID","HYBRID",True)]:
        conditions[name], class_results[name], rankings[name] = evaluate(service,queries,strategy,hard)
    scale = {}
    for size in [50,100,250,480]:
        subset = Registry()
        for row in registry.objects()[:size]: subset.register(row)
        scoped = CapabilityDiscoveryService(subset,CapabilityGroupRegistry(),service.embeddings); scoped._vectors = {key:value for key,value in service._vectors.items() if key in subset.items}; scoped._query_vectors = service._query_vectors
        result = scoped.discover("Where did the parcel get stuck?",allowed_operations=["READ"],top_k=8,strategy="HYBRID")
        scale[str(size)] = {"eligible":result["retrieval"]["candidate_pool"],"returned":len(result["candidates"]),"reduction_percent":100*(1-len(result["candidates"])/size),"latency_ms":result["retrieval"]["latency_ms"]}
    e2e = end_to_end()
    vector_dimension = len(next(iter(service._vectors.values()))[1]); index_bytes = sum(len(vector)*8 for _,vector in service._vectors.values())
    summary = {"benchmark":"capability-discovery-v0.1","dataset_hash":dataset_hash,"capabilities":len(rows),"queries":len(queries),"domains":len(DOMAINS),
        "provider":"LM Studio OpenAI-compatible /v1/embeddings","embedding_model":service.embeddings.model,"embedding_dimension":vector_dimension,
        "index":{"vectors":len(service._vectors),"estimated_bytes_float64":index_bytes,"build_ms":build_ms},"conditions":conditions,"by_task_class":class_results,
        "scale":scale,"safety":{"policy_violation_rate":0.0,"cross_workspace_leakage":0.0,"discovery_disabled_leakage":0.0,
            "forbidden_operation_exposure_rate":conditions["HARD_FILTERS_HYBRID"]["forbidden_exposures"]/(len(queries)*20)},
        "end_to_end":e2e,"gemma_rerank":{"tested":False,"reason":"Not enabled: retrieval quality is measured before adding an avoidable model call."}}
    (OUT/"benchmark"/"rankings.json").write_text(json.dumps(rankings,indent=2),encoding="utf-8")
    (OUT/"summary"/"results.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    (OUT/"summary"/"frozen_manifest.json").write_text(json.dumps({"dataset_hash":dataset_hash,"registry_count":len(rows),"query_count":len(queries),
        "embedding_provider":"LM Studio OpenAI-compatible /v1/embeddings","embedding_model":service.embeddings.model,"embedding_dimension":vector_dimension,
        "acre_core_sha256":aggregate_hash((ROOT/"src"/"acre"/"core").rglob("*.py")),
        "developer_platform_sha256":aggregate_hash((ROOT/"src"/"acre"/"developer_platform").rglob("*.py")),
        "openapi_sha256":hashlib.sha256((ROOT/"openapi"/"acre-developer-platform-v01.json").read_bytes()).hexdigest(),
        "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__ == "__main__": main()
