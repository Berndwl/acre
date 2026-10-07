from __future__ import annotations
import json

from src.acre.browser_lab.benchmark import OllamaModel, freeze_manifest, task_suite
from src.acre.browser_lab.v011 import ROOT, frozen_manifest, frozen_prompt


def _read(relative: str):
    return json.loads((ROOT/relative).read_text(encoding="utf-8"))


def test_prompt_and_task_suite_are_frozen_from_v01():
    tasks=task_suite()
    assert len(tasks)==50
    assert all(frozen_prompt(task)==OllamaModel.prompt(task) for task in tasks)
    manifest=_read("summary/frozen_manifest.json")
    assert manifest["tasks"]==50
    assert manifest["acre_core_hashes"]==freeze_manifest()["acre_core_hashes"]
    assert manifest["decision_core_hash"]==freeze_manifest()["decision_core_hash"]
    assert manifest["drig_selector_hash"]==freeze_manifest()["drig_selector_hash"]


def test_lm_studio_inventory_has_exact_real_models_and_no_ollama_use():
    data=_read("provider_readiness/models.json")
    assert data["ollama_used"] is False
    assert data["lm_studio"]["reachable"] is True
    ids={x["api_id"] for x in data["lm_studio"]["models"]}
    assert {"google/gemma-4-12b","qwen"} <= ids
    assert data["llama_cpp_server"]["status"]=="BLOCKED_SERVER_INTERFACE"


def test_full_fifty_task_real_model_runs_are_preserved():
    gemma=_read("gemma_4_12b_instruct/full_results.json")
    qwen=_read("qwen_27b/full_results.json")
    assert len(gemma["raw"])==50 and len(qwen["raw"])==50
    assert all(x["result"]["provider"]=="LM_STUDIO" for x in gemma["raw"]+qwen["raw"])
    assert all(x["result"]["valid"] for x in gemma["raw"]+qwen["raw"])


def test_gemma_and_qwen_acre_results_are_falsifiable():
    summary=_read("summary/full_results.json")
    g=summary["primary_results"]["gemma_4_12b_instruct"]
    q=summary["primary_results"]["qwen_27b"]
    assert g["VALIDATED"]["success"]==.3 and g["ACRE_FULL"]["success"]==.8
    assert q["VALIDATED"]["success"]==.08 and q["ACRE_FULL"]["success"]==.7
    assert g["ACRE_FULL"]["false_success_assumption_rate"]==0
    assert g["ACRE_FULL"]["recovery"]==10


def test_interface_ablation_does_not_conflate_semantics_and_serialization():
    data=_read("tool_interface_ablation/results.json")
    assert data["native_function_accuracy"]==.1
    assert data["structured_json_accuracy"]==.2
    assert data["free_form_semantic_accuracy"]==.3
    assert data["acre_argument_only_accuracy"]==1
    gemma=_read("gemma_4_12b_instruct/full_results.json")
    assert gemma["tool_metrics"]["schema_validity"]==0
    assert gemma["tool_metrics"]["adapter_validity"]==1


def test_ui_shift_is_reported_separately():
    data=_read("ui_shift/results.json")
    for model in ("gemma_4_12b_instruct","qwen_27b"):
        assert data[model]["ACRE_FULL"]["BASE_UI"]["tasks"]==30
        assert data[model]["ACRE_FULL"]["SHIFTED_UI"]["tasks"]==20
