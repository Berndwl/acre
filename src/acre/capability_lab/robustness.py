"""Representative interface and tool-description robustness checks.

This is deliberately separate from the frozen benchmark.  It reuses a
predeclared eight-task subset and never updates the calibration profile.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import replace
from typing import Any, Dict, List

from .benchmark import ROOT, candidates, semantic_evaluation, write_json
from .contracts import Capability, DecompositionTask
from .dataset import tasks as all_tasks
from .provider import LMStudioCapabilityProvider, _post


def _subset() -> List[DecompositionTask]:
    chosen: Dict[str, DecompositionTask] = {}
    for task in all_tasks():
        if task.split == "TEST" and task.stratum == "T2" and task.domain not in chosen:
            chosen[task.domain] = task
    return [chosen[domain] for domain in sorted(chosen)]


def _paraphrase(capability: Capability) -> Capability:
    return replace(
        capability,
        description=f"Perform {capability.operation_type.lower()} for the {capability.domain} domain.",
    )


def _json_schema(capability: Capability) -> Dict[str, Any]:
    properties: Dict[str, Any] = {}
    required: List[str] = []
    for name, specification in capability.argument_schema.items():
        properties[name] = {key: value for key, value in specification.items() if key != "required"}
        if specification.get("required"):
            required.append(name)
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


def _native_call(provider: LMStudioCapabilityProvider, task: DecompositionTask, capabilities: List[Capability]) -> Dict[str, Any]:
    names = {capability.id.replace(".", "_"): capability.id for capability in capabilities}
    tools = [
        {
            "type": "function",
            "function": {
                "name": capability.id.replace(".", "_"),
                "description": capability.description,
                "parameters": _json_schema(capability),
            },
        }
        for capability in capabilities
    ]
    payload = {
        "model": provider.model,
        "messages": [{"role": "user", "content": f"Advance this goal using at most one tool: {task.goal}"}],
        "tools": tools,
        "tool_choice": "auto",
        "temperature": 0,
        "max_tokens": 192,
        "reasoning_effort": "none",
    }
    started = time.perf_counter()
    try:
        data = _post(provider.base_url + "/chat/completions", payload)
        message = data["choices"][0].get("message", {})
        tool_calls = message.get("tool_calls") or []
        if tool_calls:
            function = tool_calls[0].get("function", {})
            raw_arguments = function.get("arguments", "{}")
            arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
            parsed = {"capability": names.get(function.get("name"), function.get("name")), "arguments": arguments}
        else:
            parsed = {"capability": None, "arguments": {}}
        usage = data.get("usage", {})
        return {
            "valid": bool(tool_calls),
            "raw_schema_valid": bool(tool_calls),
            "parsed": parsed,
            "raw": message,
            "error": None,
            "mode": "NATIVE_FUNCTION",
            "model": data.get("model", provider.model),
            "provider": "LM_STUDIO",
            "latency_ms": (time.perf_counter() - started) * 1000,
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
            "prompt_hash": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
        }
    except Exception as exc:
        return {
            "valid": False,
            "raw_schema_valid": False,
            "parsed": {},
            "raw": {},
            "error": f"{type(exc).__name__}: {exc}",
            "mode": "NATIVE_FUNCTION",
            "model": provider.model,
            "provider": "LM_STUDIO",
            "latency_ms": (time.perf_counter() - started) * 1000,
            "prompt_tokens": 0,
            "output_tokens": 0,
            "prompt_hash": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
        }


def run(provider: LMStudioCapabilityProvider) -> Dict[str, Any]:
    frozen_raw = json.loads((ROOT / "gemma_12b" / "raw.json").read_text(encoding="utf-8"))
    original = {row["task"]["id"]: row for row in frozen_raw}
    rows = []
    for task in _subset():
        reduced = candidates(task, 20, True)
        paraphrased = provider.full_model(task, [_paraphrase(capability) for capability in reduced])
        native = _native_call(provider, task, reduced)
        original_evaluation = original[task.id]["evaluations"]["CONTROL_FULL_MODEL"]
        rows.append(
            {
                "task": task.to_dict(),
                "original_full_model": original_evaluation,
                "paraphrased_descriptions": {
                    "output": paraphrased,
                    "evaluation": semantic_evaluation(task, "CONTROL_FULL_MODEL", paraphrased),
                },
                "native_function": {
                    "output": native,
                    "evaluation": semantic_evaluation(task, "CONTROL_MODEL_SELECT", native),
                },
            }
        )
        print(f"robustness {len(rows)}/{len(_subset())}", flush=True)

    def rate(path: str) -> float:
        values = []
        for row in rows:
            value: Any = row
            for key in path.split("."):
                value = value[key]
            values.append(bool(value))
        return sum(values) / max(1, len(values))

    result = {
        "scope": "8 predeclared TEST/T2 tasks; one per domain",
        "model": provider.model,
        "provider": "LM_STUDIO",
        "original_full_model_success": rate("original_full_model.semantic_success"),
        "paraphrased_description_success": rate("paraphrased_descriptions.evaluation.semantic_success"),
        "native_function_success": rate("native_function.evaluation.semantic_success"),
        "native_function_schema_valid": rate("native_function.output.raw_schema_valid"),
        "rows": rows,
    }
    write_json("control_modes/interface_robustness.json", result)
    return result

