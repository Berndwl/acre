"""End-to-end smoke tests for CLI runner and result contract."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import pytest


def test_cli_smoke_run(tmp_path):
    track_dir = Path(__file__).resolve().parents[1]
    run_script = track_dir / "run.py"

    cmd = [
        sys.executable,
        str(run_script),
        "--mode", "smoke",
        "--mock-embedder",
        "--out-dir", str(tmp_path),
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"run.py failed:\n{res.stderr}\n{res.stdout}"

    result_json = tmp_path / "result.json"
    assert result_json.is_file(), "result.json was not created"

    doc = json.loads(result_json.read_text(encoding="utf-8"))
    assert doc["format"] == "acre.research.track-result/1"
    assert doc["track_id"] == "h11_distill"
    assert doc["hypothesis_id"] == "H11"
    assert doc["execution_status"] in {"COMPLETE", "PARTIAL", "BLOCKED"}
    assert doc["verdict"] in {"SUPPORTED", "NOT_SUPPORTED", "INCONCLUSIVE"}
    assert isinstance(doc["comparisons"], list)
    assert len(doc["comparisons"]) > 0
