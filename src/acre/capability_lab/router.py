"""Transparent, profile-driven allocation of model control."""

from __future__ import annotations
import hashlib, json, re
from collections import defaultdict
from dataclasses import asdict
from typing import Any, Dict, Iterable, List
from .contracts import ControlMode, DecompositionTask, ModelCapabilityProfile


class DynamicControlAllocator:
    version="profile-router-v0.1"
    def __init__(self,profile: ModelCapabilityProfile): self.profile=profile

    def choose(self,task: DecompositionTask,direct_complete: bool,candidate_count: int,risk: str,capability_id: str="",granularity: str="CAPABILITY") -> Dict[str,Any]:
        domain=self.profile.global_metrics
        if granularity in {"DOMAIN","CAPABILITY"}: domain=self.profile.domains.get(task.domain,domain)
        if granularity=="CAPABILITY": domain=self.profile.capabilities.get(capability_id,domain)
        thresholds=self.profile.thresholds
        if direct_complete: mode=ControlMode.DIRECT
        elif task.metadata.get("missing_authoritative_context"): mode=ControlMode.ESCALATE
        elif risk=="HIGH_IMPACT": mode=ControlMode.ESCALATE
        elif task.semantic_ambiguity:
            mode=ControlMode.SEMANTIC_ACTION if domain.get("semantic_action",0)>=thresholds["semantic"] else ControlMode.ESCALATE
        elif domain.get("argument_only",0)>=thresholds["argument"]: mode=ControlMode.ARGUMENT_ONLY
        elif candidate_count<=3 and domain.get("model_select",0)>=thresholds["selection"]: mode=ControlMode.MODEL_SELECT
        else: mode=ControlMode.ESCALATE
        return {"control_mode":mode.value,"reason":self._reason(mode,direct_complete,domain,risk),"profile_version":self.profile.profile_version,"profile_granularity":granularity}

    @staticmethod
    def _reason(mode: ControlMode,direct: bool,domain: Dict[str,float],risk: str) -> str:
        if direct: return "Capability and arguments are deterministically available."
        if risk=="HIGH_IMPACT": return "High-impact action requires escalation/authorization."
        if mode==ControlMode.ARGUMENT_ONLY: return "Capability selection is reliable; semantic argument binding is empirically sufficient."
        if mode==ControlMode.SEMANTIC_ACTION: return "The goal is ambiguous and the domain semantic-action profile meets the frozen threshold."
        if mode==ControlMode.MODEL_SELECT: return "A reduced candidate set is available and selection reliability meets the frozen threshold."
        return "The current model/control profile is insufficient for this context."


def build_profile(model: str,provider: str,calibration: List[Dict[str,Any]]) -> ModelCapabilityProfile:
    domains=defaultdict(lambda:defaultdict(list)); capabilities=defaultdict(lambda:defaultdict(list)); global_=defaultdict(list)
    for row in calibration:
        domain=row["task"]["domain"]; cap=row["task"]["expected_capability"]
        for label,key in (("full_model","CONTROL_FULL_MODEL"),("model_select","CONTROL_MODEL_SELECT"),("semantic_action","CONTROL_SEMANTIC_ACTION"),("argument_only","CONTROL_ARGUMENT_ONLY")):
            if key in row["evaluations"]:
                value=float(row["evaluations"][key]["semantic_success"]); domains[domain][label].append(value); capabilities[cap][label].append(value); global_[label].append(value)
    mean=lambda values:sum(values)/len(values) if values else 0.0
    global_metrics={k:mean(v) for k,v in global_.items()}; domain_metrics={d:{k:mean(v) for k,v in m.items()} for d,m in domains.items()}; cap_metrics={d:{k:mean(v) for k,v in m.items()} for d,m in capabilities.items()}
    payload={"model":model,"provider":provider,"global":global_metrics,"domains":domain_metrics,"capabilities":cap_metrics,"source":[x["task"]["id"] for x in calibration]}
    hash_=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    return ModelCapabilityProfile(model,provider,"CALIBRATION","profile-v0.1-frozen",global_metrics,domain_metrics,cap_metrics,
        {"argument":.6,"semantic":.45,"selection":.55},payload["source"],hash_)
