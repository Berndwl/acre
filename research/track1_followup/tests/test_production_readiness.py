"""Contract tests for the production-readiness release gate."""
from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path

from research.track1_followup.run_production_readiness import run


ROOT = Path(__file__).resolve().parents[1]


def test_current_evidence_is_blocked_without_fabricating_passes():
    result = run(Namespace(
        h5=ROOT / "external_web_samples_8.json",
        h2=ROOT / "fase3_h2_metrics.json",
        h10=ROOT / "fase4_h10_metrics.json",
        h12=ROOT / "h12_live_measurements_100.json",
    ))
    assert result["status"] == "BLOCKED"
    assert "H5" in result["blocked_gates"]
    assert "H2" in result["blocked_gates"]
    assert "H12" in result["blocked_gates"]
    assert "H10" not in result["blocked_gates"]


def test_h12_gate_requires_one_hundred_measurements():
    source = json.loads((ROOT / "h12_live_measurements_corrected.json").read_text(encoding="utf-8"))
    source["measurements"] = source["measurements"] * 5
    path = ROOT / ".test_h12_gate_tmp.json"
    try:
        path.write_text(json.dumps(source), encoding="utf-8")
        from research.track1_followup.run_production_readiness import gate_h12
        assert gate_h12(path)["status"] == "PASS"
    finally:
        path.unlink(missing_ok=True)
