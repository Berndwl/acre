"""Shared helpers for the public benchmark harness: data cache, metrics, result files."""
from __future__ import annotations

import json
import math
import platform
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache" / "public_bench"
RESULTS = ROOT / "results" / "public_benchmarks"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def fetch(url: str, name: str) -> Path:
    """Downloads `url` into the cache once and returns the local path."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if not path.exists():
        tmp = path.with_suffix(path.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(path)
    return path


def hf_file(repo: str, filename: str) -> Path:
    url = f"https://huggingface.co/datasets/{repo}/resolve/main/{filename}"
    return fetch(url, repo.replace("/", "__") + "__" + filename.replace("/", "__"))


def wilson(k: int, n: int, z: float = 1.96) -> Tuple[float, float]:
    """95% Wilson score interval for a proportion."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def classification_report(gold: Sequence[str], pred: Sequence[str], labels: Sequence[str]) -> Dict[str, Any]:
    n = len(gold)
    correct = sum(g == p for g, p in zip(gold, pred))
    per_label = {}
    f1s = []
    for lab in labels:
        tp = sum(g == lab and p == lab for g, p in zip(gold, pred))
        fp = sum(g != lab and p == lab for g, p in zip(gold, pred))
        fn = sum(g == lab and p != lab for g, p in zip(gold, pred))
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        f1s.append(f1)
        per_label[lab] = {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}
    lo, hi = wilson(correct, n)
    return {
        "n": n,
        "accuracy": round(correct / n, 4) if n else 0.0,
        "accuracy_ci95": [round(lo, 4), round(hi, 4)],
        "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else 0.0,
        "per_label": per_label,
        "predicted_distribution": dict(Counter(pred)),
    }


def risk_coverage(confidences: Sequence[float], correct: Sequence[bool], coverages: Iterable[float] = (1.0, 0.8, 0.6, 0.4, 0.2)) -> Dict[str, Any]:
    """Selective prediction: error rate on the most confident fraction, plus AURC (lower is better)."""
    order = sorted(range(len(confidences)), key=lambda i: -confidences[i])
    n = len(order)
    table = {}
    for c in coverages:
        k = max(1, int(round(c * n)))
        errs = sum(not correct[i] for i in order[:k])
        table[f"{c:.0%}"] = round(errs / k, 4)
    errs = 0
    aurc = 0.0
    for rank, i in enumerate(order, start=1):
        errs += not correct[i]
        aurc += errs / rank
    return {"risk_at_coverage": table, "aurc": round(aurc / n, 4) if n else 0.0}


def environment() -> Dict[str, Any]:
    info: Dict[str, Any] = {"python": platform.python_version(), "platform": platform.platform()}
    try:
        import torch

        info["torch"] = torch.__version__
        info["cuda_device"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    except Exception:
        pass
    try:
        info["git_commit"] = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        pass
    return info


def write_result(name: str, payload: Dict[str, Any]) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = {"benchmark": name, "run_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "environment": environment(), **payload}
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


class Timer:
    def __enter__(self):
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.ms = (time.perf_counter() - self.t0) * 1000.0
