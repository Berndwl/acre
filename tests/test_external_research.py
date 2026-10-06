"""External Research Lab contract tests; no external credentials required."""

from src.acre.external_research.lab import EXTERNAL_RESEARCH_LAB


def test_external_catalog_is_explicit_about_readiness():
    catalog = EXTERNAL_RESEARCH_LAB.benchmark_catalog()
    assert {x["slug"] for x in catalog} == {"longmemeval", "osworld", "synthetic_hospital", "health_agent", "swe_bench"}
    assert all(x["status"] != "READY" for x in catalog)


def test_controlled_modules_return_comparison_rows():
    assert len(EXTERNAL_RESEARCH_LAB.evaluate_module("world-models", [1, 7])["conditions"]) == 4
    assert len(EXTERNAL_RESEARCH_LAB.evaluate_module("rl-teacher", [1, 7])["conditions"]) == 5
    assert len(EXTERNAL_RESEARCH_LAB.evaluate_module("self-improvement")["conditions"]) == 4
    assert len(EXTERNAL_RESEARCH_LAB.evaluate_module("model-arbitration", [1, 7])["conditions"]) == 6


def test_ground_truth_boundary_is_explicit():
    adapter = EXTERNAL_RESEARCH_LAB.prepare_benchmark("longmemeval")
    assert adapter["status"].startswith("BLOCKED")
