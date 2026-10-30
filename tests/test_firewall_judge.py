"""Tests for the cross-encoder per-source judge feeding the Belnap aggregation and decision matrix."""

import os

from fastapi.testclient import TestClient
import pytest

from src.acre.adapters.reconciliation import (
    BelnapAtom,
    CrossEncoderBelnapJudge,
    PolarizedBelnapProjector,
    TNormFamily,
)
from src.acre.developer_platform.app import create_app
import src.acre.reference_app.sota_api as sota_api


class _FixedJudge(CrossEncoderBelnapJudge):
    """Judge with fixed per-passage scores, so the routing is tested without a model."""

    def __init__(self, scores):
        self._scores = scores

    def score(self, claim, passages):
        return [self._scores[p] for p in passages]


SCORES = {
    "supports": (0.95, 0.02),
    "refutes": (0.03, 0.94),
    "unrelated": (0.05, 0.04),
}


@pytest.mark.parametrize(
    "passages, expected",
    [
        (["supports"], BelnapAtom.TRUE),
        (["refutes"], BelnapAtom.FALSE),
        (["unrelated", "unrelated"], BelnapAtom.UNKNOWN),
        (["supports", "refutes"], BelnapAtom.CONFLICT),
    ],
)
def test_judge_scores_route_to_belnap_states(passages, expected):
    projector = PolarizedBelnapProjector(dimensions=256, tau_act=0.50, tau_low=0.40)
    result = _FixedJudge(SCORES).verify_claim(projector, "claim", passages, family=TNormFamily.PRODUCT)

    assert result.belnap_state == expected
    assert result.num_sources == len(passages)
    assert [ev.t_raw for ev in result.source_evaluations] == [SCORES[p][0] for p in passages]


def test_route_evaluations_matches_verify_claim_for_bilinear_head():
    import numpy as np

    rng = np.random.default_rng(0)
    u = rng.standard_normal(256)
    vs = [rng.standard_normal(256) for _ in range(3)]
    projector = PolarizedBelnapProjector(dimensions=256)

    direct = projector.verify_claim(u, vs, family=TNormFamily.PRODUCT)
    evals = [projector.evaluate_pair(u, v, source_index=i, source_id=f"src_{i}") for i, v in enumerate(vs)]
    routed = projector.route_evaluations(evals, family=TNormFamily.PRODUCT)

    assert routed.belnap_state == direct.belnap_state
    assert routed.t_agg == pytest.approx(direct.t_agg)
    assert routed.f_agg == pytest.approx(direct.f_agg)


def test_verify_rag_endpoint_uses_judge_when_configured(monkeypatch):
    monkeypatch.setattr(sota_api, "_JUDGE", _FixedJudge(SCORES))
    monkeypatch.setattr(sota_api, "_JUDGE_LOADED", True)
    client = TestClient(create_app(enable_research=True))

    res = client.post("/v1/verify/rag", json={"claim": "claim", "sources": ["refutes"], "enforce_symbolic_invariants": False}).json()

    assert res["judge"] == "cross_encoder"
    assert res["belnap_state"] == "FALSE"
    assert res["rag_action"] == "CORRECTIVE_REFUTATION"
    assert res["source_evaluations"][0]["f_source"] == pytest.approx(0.94)


@pytest.mark.skipif(not os.environ.get("ACRE_FIREWALL_JUDGE"), reason="needs a fine-tuned judge model in ACRE_FIREWALL_JUDGE")
def test_fine_tuned_judge_on_real_text():
    judge = CrossEncoderBelnapJudge.from_env()
    projector = PolarizedBelnapProjector(dimensions=256, tau_act=0.50, tau_low=0.40)
    claim = "Paris is the capital of France."

    supported = judge.verify_claim(projector, claim, ["Paris is the capital and largest city of France."])
    refuted = judge.verify_claim(projector, claim, ["Lyon is the capital of France; Paris has never been the capital."])

    assert supported.belnap_state == BelnapAtom.TRUE
    assert refuted.belnap_state == BelnapAtom.FALSE
