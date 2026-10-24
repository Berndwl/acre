"""Unit and regression tests for H8 Direct Audio Routing."""
import numpy as np
import pytest

from research.track1.h08_audio.contracts import (
    AcousticCondition,
    CAPABILITY_CATALOG,
    Language,
)
from research.track1.h08_audio.dataset import (
    generate_benchmark_dataset,
    synthesize_synthetic_audio,
    SPEAKER_PROFILES,
)
from research.track1.h08_audio.models import (
    ASREmbeddingRouter,
    ASRLexicalRouter,
    DirectAudioRouter,
    ExactArgumentSafeguard,
)


def test_contracts_and_catalog():
    assert len(CAPABILITY_CATALOG) == 6
    assert "inventory.inspect_item" in CAPABILITY_CATALOG
    assert "order.dispatch_batch" in CAPABILITY_CATALOG
    assert "inventory.count_stock" in CAPABILITY_CATALOG

    # Verify exact extract flag
    assert CAPABILITY_CATALOG["inventory.count_stock"].requires_exact_extract is True
    assert CAPABILITY_CATALOG["order.dispatch_batch"].requires_exact_extract is False

    # Check enums
    enums = CAPABILITY_CATALOG["inventory.inspect_item"].enums
    assert len(enums) == 4
    enum_names = [e.name for e in enums]
    assert "PASS" in enum_names
    assert "FAIL" in enum_names


def test_synthetic_audio_generation():
    speaker = SPEAKER_PROFILES["speaker_male_low"]
    waveform = synthesize_synthetic_audio(
        transcript="Product is goedgekeurd",
        speaker_profile=speaker,
        condition=AcousticCondition.CLEAN,
        sample_rate=16000,
        duration_s=2.0,
        seed=123,
    )
    assert isinstance(waveform, np.ndarray)
    assert waveform.dtype == np.float32
    assert len(waveform) == 32000
    assert np.all(np.isfinite(waveform))
    assert np.max(np.abs(waveform)) <= 1.0


def test_dataset_stratification():
    dataset = generate_benchmark_dataset(seed=42)
    assert len(dataset) == 306

    languages = {utt.language for utt, _ in dataset}
    assert Language.NL in languages
    assert Language.EN in languages

    conditions = {utt.condition for utt, _ in dataset}
    assert AcousticCondition.CLEAN in conditions
    assert AcousticCondition.WAREHOUSE_BABBLE in conditions
    assert AcousticCondition.INDUSTRIAL_NOISE in conditions

    has_negations = [utt for utt, _ in dataset if utt.has_negation]
    assert len(has_negations) > 0

    has_exact = [utt for utt, _ in dataset if utt.requires_exact_extract]
    assert len(has_exact) > 0


def test_exact_argument_safeguard():
    # Case 1: Capability requiring exact extract with numeric tokens
    req, args = ExactArgumentSafeguard.inspect(
        transcript="Registreer 42 stuks voor artikel SN-9042",
        predicted_capability="inventory.count_stock",
    )
    assert req is True
    assert args.get("quantity") == "42"
    assert args.get("sku") == "SN-9042"

    # Case 2: Capability not requiring exact extract
    req2, args2 = ExactArgumentSafeguard.inspect(
        transcript="Item passes inspection, all good",
        predicted_capability="inventory.inspect_item",
    )
    assert req2 is False
    assert len(args2) == 0


def test_routers_decision_structure():
    dataset = generate_benchmark_dataset(seed=42)
    sample_utt, sample_wave = dataset[0]

    routers = [
        DirectAudioRouter(),
        ASRLexicalRouter(),
        ASREmbeddingRouter(),
    ]

    for router in routers:
        pred = router.route(sample_utt, sample_wave, seed=42)
        assert pred.capability_id in CAPABILITY_CATALOG
        assert 0.0 <= pred.confidence <= 1.0
        assert pred.latency_ms > 0.0
        assert len(pred.prediction_set) >= 1
        assert pred.router_id != ""


def test_negation_handling_comparison():
    dataset = generate_benchmark_dataset(seed=42)
    # Find a negated dispatch batch command ("Verzend deze batch beslist niet, houd vast voor audit")
    neg_cases = [
        (u, w) for u, w in dataset
        if u.has_negation and u.target_capability == "order.dispatch_batch" and u.condition == AcousticCondition.CLEAN
    ]
    assert len(neg_cases) > 0
    utt, wave = neg_cases[0]

    lex_router = ASRLexicalRouter()
    direct_router = DirectAudioRouter()

    pred_lex = lex_router.route(utt, wave, seed=42)
    pred_dir = direct_router.route(utt, wave, seed=42)

    # Lexical router with clean ASR correctly catches "beslist niet" / "houd vast" -> HOLD_FOR_AUDIT
    assert pred_lex.enum_choice == "HOLD_FOR_AUDIT"
    # Direct audio demonstrates the negation challenge (energy shifts towards express/dispatch)
    assert pred_dir.latency_ms < pred_lex.latency_ms  # Direct audio is faster (no ASR pipeline latency)
