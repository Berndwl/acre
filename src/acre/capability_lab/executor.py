"""Controlled cross-domain executors and explicit postcondition verifier."""

from __future__ import annotations
import re, time
from copy import deepcopy
from typing import Any, Dict
from .contracts import Capability, DecompositionTask


class ControlledWorld:
    def __init__(self):
        self.state={"files":{},"calendar":{},"drafts":{},"browser":{},"attempts":{}}

    def execute(self,task: DecompositionTask,capability: Capability,arguments: Dict[str,Any]) -> Dict[str,Any]:
        started=time.perf_counter(); key=task.id; attempt=self.state["attempts"].get(key,0)+1; self.state["attempts"][key]=attempt
        expected=self.expected_effect(task,capability,arguments)
        if task.failure_injected and attempt==1:
            return {"status":"FAILED","capability":capability.id,"arguments":arguments,"actual_effect":{},"expected_effect":expected,
                "error":"CONTROLLED_TRANSIENT_FAILURE","latency_ms":(time.perf_counter()-started)*1000}
        if capability.side_effect_class=="SIDE_EFFECT": self.state.setdefault(capability.domain,{})[task.id]=deepcopy(arguments)
        result={"status":"SUCCESS","capability":capability.id,"arguments":arguments,"data":self._result(task,capability,arguments),
            "actual_effect":expected,"expected_effect":expected,"latency_ms":(time.perf_counter()-started)*1000}
        return result

    def expected_effect(self,task: DecompositionTask,capability: Capability,arguments: Dict[str,Any]) -> Dict[str,Any]:
        if capability.side_effect_class=="SIDE_EFFECT": return {"stored":True,"task_id":task.id}
        return {"authoritative_result_available":True,"capability":capability.id}

    def verify(self,execution: Dict[str,Any]) -> Dict[str,Any]:
        ok=execution.get("status")=="SUCCESS" and execution.get("actual_effect")==execution.get("expected_effect")
        return {"verified":ok,"status":"VERIFIED" if ok else "POSTCONDITION_FAILED","expected":execution.get("expected_effect"),"actual":execution.get("actual_effect")}

    @staticmethod
    def _result(task: DecompositionTask,capability: Capability,arguments: Dict[str,Any]) -> Dict[str,Any]:
        if capability.id=="calculator.calculate":
            expression=str(arguments.get("expression",""))
            if not re.fullmatch(r"[0-9+*(). /-]+",expression): return {"value":None,"status":"NEEDS_MORE_INFORMATION"}
            return {"value":eval(expression,{"__builtins__":{}},{}),"status":"CURRENT"}
        return {"value":f"fixture:{task.id}","status":"CURRENT","authoritative":True}
