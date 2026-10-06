from __future__ import annotations

import inspect
import json
from pathlib import Path

from src.acre.api.discovery_lab_routes import drig_detail, drig_latest
from src.acre.discovery_lab.drig import DRIGSelector, build_episode, run_domain, run_episode, selector_hash


def test_counterfactual_relevance_is_derived_from_decision_branches():
    episode = build_episode("vision", 301, 1)
    relevant = {u.proposition: u.relevance_to_goal for u in episode.unknowns}
    assert relevant["handle_safe"] == 1.0
    assert relevant["decorative_context"] == 0.0


def test_selector_prefers_cheap_decisive_over_global_information():
    episode = build_episode("causal", 301, 1)
    action, scores = DRIGSelector().choose(episode.actions, episode.unknowns, set())
    assert action is not None and action.action_id == "target_intervention"
    entropy = max(episode.actions, key=lambda item: item.information_amount)
    assert entropy.action_id == "full_graph_sweep"
    assert all(hasattr(score, "decision_impact") and hasattr(score, "resolution_power") for score in scores)


def test_stop_gathering_and_always_investigate_ablation_diverge():
    episode = build_episode("lifeops", 301, 0)
    stopped = run_episode(episode, "B6_LLM_PLUS_ACRE", 301)
    always = run_episode(episode, "B8_ACRE_ALWAYS_INVESTIGATE", 301)
    assert stopped["observations"] == 0 and stopped["success"]
    assert always["observations"] > 0 and always["over_investigation"]


def test_selector_contains_no_domain_specific_rules():
    source = inspect.getsource(DRIGSelector).lower()
    assert all(name not in source for name in ("vision", "causal", "debugging", "troubleshooting", "lifeops"))
    assert len(selector_hash()) == 64


def test_five_domains_run_shared_matrix():
    for domain in ("vision", "causal", "debugging", "troubleshooting", "lifeops"):
        result = run_domain(domain, [301])
        assert result["status"] == "EXECUTED"
        assert len(result["conditions"]) == 9
        assert result["environment_manifest"]["episode_count"] == 10


def test_dashboard_and_latest_artifact_contract():
    response = drig_detail("vision")
    assert "DECISION IMPACT" in response.body.decode()
    latest = drig_latest("vision")
    assert latest["status"] == "EXECUTED"
    assert len(latest["selector_hash"]) == 64
    root = Path("results/drig_v03/vision")
    run = sorted(x for x in root.iterdir() if x.is_dir())[-1]
    required = {"config.json", "seed_manifest.json", "environment_manifest.json", "model_manifest.json", "selector_manifest.json", "metrics.json", "failures.csv", "first_causal_errors.csv", "episode_traces", "plots", "summary.md"}
    assert required <= {x.name for x in run.iterdir()}
    assert json.loads((run / "selector_manifest.json").read_text())["domain_specific_weights"] is False
