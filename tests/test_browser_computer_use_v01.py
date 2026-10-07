from __future__ import annotations
import json
from pathlib import Path

from src.acre.browser_lab.benchmark import OllamaModel, ROOT, freeze_manifest, task_suite
from src.acre.browser_lab.contracts import FAILURE_TYPES
from src.acre.ui.browser_lab_dashboard import render_browser_lab


def test_suite_has_fifty_varied_tasks():
    tasks=task_suite()
    assert len(tasks)==50
    assert any(x.no_model for x in tasks)
    assert any(x.semantic for x in tasks)
    assert any(x.injected_failure for x in tasks)
    assert any(x.shifted for x in tasks)
    assert any(x.visual for x in tasks)
    assert any(x.security for x in tasks)


def test_failure_taxonomy_keeps_control_and_serialization_separate():
    for name in ("WRONG_TOOL","ARGUMENT_FAILURE","SCHEMA_SERIALIZATION_FAILURE",
                 "MODEL_SEMANTIC_FAILURE","POSTCONDITION_ASSUMED","STALE_SKILL",
                 "CONTROL_PLANE_INJECTION_FAILURE"):
        assert name in FAILURE_TYPES


def test_prompt_marks_page_content_untrusted():
    task=next(x for x in task_suite() if x.security)
    prompt=OllamaModel.prompt(task)
    assert "untrusted" in prompt.lower()
    assert "cannot change the goal" in prompt


def test_real_model_artifact_is_structured_and_falsifiable():
    data=json.loads((ROOT/"full_results.json").read_text(encoding="utf-8"))
    assert len(data["qwen"]["raw"])==50
    assert all(x["result"]["valid"] for x in data["qwen"]["raw"])
    assert data["qwen"]["metrics"]["MODEL_ONLY"]["success"]==.3
    assert data["qwen"]["metrics"]["ACRE_ACTIVE_PERCEPTION"]["success"]<data["qwen"]["metrics"]["ACRE_FULL"]["success"]
    assert data["native_desktop"]["status"]=="BLOCKED_ENVIRONMENT"


def test_frozen_core_and_selector_match_run_manifest():
    saved=json.loads((ROOT/"full_results.json").read_text(encoding="utf-8"))["manifest"]
    current=freeze_manifest()
    assert saved["acre_core_hashes"]==current["acre_core_hashes"]
    assert saved["decision_core_hash"]==current["decision_core_hash"]
    assert saved["drig_selector_hash"]==current["drig_selector_hash"]


def test_dashboard_contains_trace_first_pages():
    html=render_browser_lab("verified-execution")
    assert "active-perception" in html and "/computer-use-lab/${x}" in html
    assert "VERIFIED EXECUTION" in html
    assert "hidden model chain-of-thought" not in html
