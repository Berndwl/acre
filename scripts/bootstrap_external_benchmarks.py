"""Canonical Windows-safe bootstrapper for official external benchmarks.

It never substitutes unofficial data. A failed acquisition is recorded with a
specific status so the dashboard can explain what must happen next.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.acre.external_research.adapters import BENCHMARK_SPECS, EXTERNAL_ROOT, BOOTSTRAP_ROOT


SOURCES = {
    "longmemeval": "https://github.com/xiaowu0162/LongMemEval.git",
    "osworld": "https://github.com/xlang-ai/OSWorld.git",
    "swe_bench": "https://github.com/SWE-bench/SWE-bench.git",
    "synthetic_hospital": None,
    "health_agent": None,
}


def classify_failure(text: str) -> str:
    lower = text.lower()
    if "not recognized" in lower or "not found" in lower and "git" in lower: return "GIT_NOT_INSTALLED"
    if "could not resolve host" in lower or "name or service not known" in lower: return "DNS_FAILURE"
    if "authentication" in lower or "permission denied" in lower and "publickey" in lower: return "AUTH_FAILURE"
    if "could not read from remote" in lower or "repository not found" in lower: return "REMOTE_UNAVAILABLE"
    if "access is denied" in lower or "permission denied" in lower: return "LOCAL_PERMISSION_FAILURE"
    if "network" in lower or "connect" in lower or "443" in lower or "timed out" in lower: return "BLOCKED_NETWORK"
    return "REMOTE_UNAVAILABLE"


def run_git(args: list[str], cwd: Path | None = None) -> tuple[int, str]:
    try:
        completed = subprocess.run(["git", *args], cwd=str(cwd) if cwd else None, text=True, capture_output=True, timeout=180)
        return completed.returncode, (completed.stdout + "\n" + completed.stderr).strip()
    except FileNotFoundError:
        return 127, "git executable not found"
    except subprocess.TimeoutExpired as exc:
        return 124, f"git timed out: {exc}"
    except OSError as exc:
        return 1, str(exc)


def discover_root(slug: str) -> Path | None:
    spec = BENCHMARK_SPECS[slug]
    configured = os.environ.get(spec["data_env"])
    candidates = [Path(configured)] if configured else []
    candidates.extend([EXTERNAL_ROOT / slug, EXTERNAL_ROOT / slug.replace("_", "-")])
    # A failed clone may leave an empty target directory behind. It is not an
    # official checkout and must not suppress a later retry.
    return next((path for path in candidates if path.exists() and ((path / ".git").exists() or (path / "README.md").exists())), None)


def manifest(slug: str, status: str, **extra: Any) -> Dict[str, Any]:
    return {"benchmark": slug, "status": status, "timestamp": datetime.now(timezone.utc).isoformat(), "official_source": SOURCES.get(slug), **extra}


def write_status(slug: str, data: Dict[str, Any]) -> None:
    BOOTSTRAP_ROOT.mkdir(parents=True, exist_ok=True)
    (BOOTSTRAP_ROOT / f"{slug}.json").write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def bootstrap_one(slug: str, download: bool = True) -> Dict[str, Any]:
    if slug not in BENCHMARK_SPECS: raise ValueError(slug)
    source = SOURCES.get(slug)
    existing = discover_root(slug)
    if existing:
        code, output = run_git(["-C", str(existing), "rev-parse", "HEAD"])
        status = "ASSETS_PRESENT" if code == 0 else "INVALID_INTEGRATION"
        result = manifest(slug, status, root=str(existing), repository_commit=output if code == 0 else None, diagnostics=output, downloaded=False)
        write_status(slug, result); return result
    if not source:
        result = manifest(slug, "NOT_CONFIGURED", reasons=["official source URL is not configured in this workspace", "provide the official checkout through the documented environment variable"], root=None)
        write_status(slug, result); return result
    target = EXTERNAL_ROOT / slug; target.parent.mkdir(parents=True, exist_ok=True)
    if not download:
        result = manifest(slug, "BOOTSTRAP_REQUIRED", reasons=["download disabled", "rerun without --no-download or use the manual PowerShell instructions"], root=str(target))
        write_status(slug, result); return result
    if shutil.which("git") is None:
        result = manifest(slug, "GIT_NOT_INSTALLED", reasons=["git executable was not found on PATH"]); write_status(slug, result); return result
    write_status(slug, manifest(slug, "DOWNLOADING", root=str(target), clone_command=f"git clone {source} {target}"))
    code, output = run_git(["clone", source, str(target)])
    if code != 0:
        status = classify_failure(output)
        result = manifest(slug, status, reasons=[output], root=str(target), clone_command=f"git clone {source} {target}")
        write_status(slug, result); return result
    write_status(slug, manifest(slug, "VALIDATING", root=str(target), diagnostics=output))
    commit_code, commit_output = run_git(["-C", str(target), "rev-parse", "HEAD"])
    result = manifest(slug, "ASSETS_PRESENT", root=str(target), repository_commit=commit_output if commit_code == 0 else None, clone_command=f"git clone {source} {target}")
    write_status(slug, result); return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Acquire and validate official ACRE external benchmark resources")
    parser.add_argument("--benchmark", choices=[*BENCHMARK_SPECS, "all"], required=True)
    parser.add_argument("--no-download", action="store_true", help="Only discover and validate local resources")
    args = parser.parse_args()
    slugs = list(BENCHMARK_SPECS) if args.benchmark == "all" else [args.benchmark]
    results = [bootstrap_one(slug, download=not args.no_download) for slug in slugs]
    print(json.dumps({"results": results}, indent=2))
    return 0 if all(r["status"] in {"ASSETS_PRESENT", "READY"} for r in results) else 2


if __name__ == "__main__":
    raise SystemExit(main())
