"""Unit and integration tests for Track H12 (Zero-Decode Bridge)."""
from __future__ import annotations

import math
import sys
from pathlib import Path
import pytest

H12_DIR = Path(__file__).resolve().parents[1]
if str(H12_DIR) not in sys.path:
    sys.path.insert(0, str(H12_DIR))

from dataset import build_raw_scenarios, create_splits, PolicyScenario, PolicyOption
from compatibility_audit import run_full_compatibility_audit
from metrics import compute_ece, compute_brier_score, percentile, evaluate_route_predictions
from adapters import DecisionOutput, BiEncoderChoiceAdapter, LlamaLogitZeroDecodeAdapter


def test_dataset_split_integrity_and_stratification():
    scenarios = build_raw_scenarios()
    assert len(scenarios) == 60

    splits = create_splits(scenarios)
    assert len(splits["train"]) == 20
    assert len(splits["dev"]) == 10
    assert len(splits["test"]) == 30

    # Ensure zero overlap
    train_ids = {s.id for s in splits["train"]}
    dev_ids = {s.id for s in splits["dev"]}
    test_ids = {s.id for s in splits["test"]}

    assert len(train_ids.intersection(dev_ids)) == 0
    assert len(train_ids.intersection(test_ids)) == 0
    assert len(dev_ids.intersection(test_ids)) == 0

    # Check stratification in test split (10 from each tier)
    tier_counts = {"tier1_intent": 0, "tier2_state": 0, "tier3_complex": 0}
    for s in splits["test"]:
        tier_counts[s.tier] += 1
    assert tier_counts["tier1_intent"] == 10
    assert tier_counts["tier2_state"] == 10
    assert tier_counts["tier3_complex"] == 10


def test_compatibility_audit_runtime_boundaries():
    audit = run_full_compatibility_audit()
    assert audit["format"] == "acre.research.h12-compatibility-audit/1"
    
    # Gemma 4 E4B llama server check
    gemma = audit["gemma_llama_cpp"]
    assert gemma["model_file_found"] is True
    assert gemma["server_active"] is True
    
    # MediaPipe Decision Maker check
    mp = audit["mediapipe_decision_maker"]
    assert mp["asset_found"] is True
    assert mp["single_pass_gemma4_backend_exists"] is False
    assert mp["explanation_streaming_api_exists"] is False

    # Cross runtime check
    kv = audit["kv_cache_analysis"]
    assert kv["mediapipe_to_llamacpp_kv_sharing"]["feasible"] is False
    assert kv["llamacpp_slot_prefix_cache_reuse"]["feasible"] is True


def test_ece_computation():
    confidences = [0.9, 0.8, 0.4, 0.3]
    correct = [True, True, False, False]
    ece = compute_ece(confidences, correct, n_bins=5)
    assert isinstance(ece, float)
    assert 0.0 <= ece <= 1.0


def test_brier_score_computation():
    probs = [{"A": 0.9, "B": 0.1}, {"A": 0.2, "B": 0.8}]
    golds = ["A", "B"]
    brier = compute_brier_score(probs, golds)
    expected = ((0.1**2 + 0.1**2) + (0.2**2 + 0.2**2)) / 2.0
    assert math.isclose(brier, round(expected, 4), abs_tol=1e-3)


def test_percentile_calculation():
    data = [10.0, 20.0, 30.0, 40.0, 50.0]
    p50 = percentile(data, 50)
    p95 = percentile(data, 95)
    assert p50 == 30.0
    assert p95 == 50.0


def test_bi_encoder_choice_adapter():
    scenario = PolicyScenario(
        id="test_01",
        tier="tier1_intent",
        title="Test BarChart",
        goal="Laat me een staafdiagram van verhuur per maand zien",
        observed_state="Geen",
        policy_rules="Kies passende visualisatie",
        options=[
            PolicyOption("A", "barchart", "Staafdiagram en grafiek"),
            PolicyOption("B", "form", "Invoerformulier voor contact"),
        ],
        gold_key="A",
        gold_id="barchart",
        rationale="Grafiek gevraagd"
    )
    adapter = BiEncoderChoiceAdapter()
    output = adapter.evaluate(scenario)
    assert output.selected_key == "A"
    assert output.confidence > 0.5
    assert output.decode_tokens == 0


def test_prompt_formatting_in_zero_decode():
    scenario = PolicyScenario(
        id="test_02",
        tier="tier2_state",
        title="Test Inventory",
        goal="Verstuur order ORD-1",
        observed_state="inventory: STALE",
        policy_rules="Eerst voorraad verifiëren",
        options=[
            PolicyOption("A", "ship", "Versturen"),
            PolicyOption("B", "refresh", "Voorraad verversen"),
        ],
        gold_key="B",
        gold_id="refresh",
        rationale="Voorraad is STALE"
    )
    adapter = LlamaLogitZeroDecodeAdapter()
    prompt = adapter.format_prompt(scenario)
    assert "<start_of_turn>user" in prompt
    assert "inventory: STALE" in prompt
    assert "[A] ship" in prompt
    assert "[B] refresh" in prompt
    assert "<start_of_turn>model" in prompt
