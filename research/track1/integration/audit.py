"""Read-only inventory and isolated offline test replay for the H1-H12 audit."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / '.cache/research-track1/integration'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory():
    reference = ROOT / 'research/research-track1.md'
    baseline = json.loads((ROOT / 'docs/research-track1/BASELINE.json').read_text())
    deviations = []
    for entry in baseline['selected_sources']:
        path = ROOT / entry['path']
        actual = digest(path) if path.is_file() else None
        if actual != entry['sha256']:
            deviations.append(dict(path=entry['path'], expected=entry['sha256'], actual=actual))
    tracks = []
    for path in sorted((ROOT / 'research/track1').glob('h*/result.json')):
        doc = json.loads(path.read_text(encoding='utf-8-sig'))
        missing = [str(p) for p in doc.get('implementation_paths', []) if not (ROOT / p).exists()]
        tracks.append(dict(
            track_id=path.parent.name, result_sha256=digest(path),
            reported_status=doc.get('execution_status'), reported_verdict=doc.get('verdict'),
            reference_present=doc.get('reference_present'), reference_sha256=doc.get('reference_sha256'),
            reference_matches=doc.get('reference_sha256') == digest(reference),
            missing_implementation_paths=missing,
            required_files={name: (path.parent / name).is_file() for name in ['PLAN.md', 'SUMMARY.md', 'run.py']},
            comparisons=len(doc.get('comparisons', [])),
        ))
    return dict(reference_path=str(reference.relative_to(ROOT)), reference_sha256=digest(reference),
                baseline_deviations=deviations, tracks=tracks)


def tests():
    """Separate processes avoid the tracks' conflicting top-level module names.

    Two embedding tests are deliberately deselected. Downloads are disabled.
    H12's compatibility test inspects local assets and probes a local server;
    it is retained to expose environment-dependent reproduction failures.
    """
    results = []
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PYTHONDONTWRITEBYTECODE='1')
    for folder in sorted((ROOT / 'research/track1').glob('h*/tests')):
        name = folder.parent.name
        local = CACHE / name
        local.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, '-m', 'pytest', str(folder), '-q', '-o',
               f'cache_dir={local / "pytest"}', '--basetemp', str(local / 'temp')]
        if name == 'h09_nli':
            cmd += ['-k', 'not test_embedding_cosine_fails_on_negation_contradictions']
        if name == 'h12_logits':
            cmd += ['-k', 'not test_bi_encoder_choice_adapter']
        try:
            run = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
            output, code = run.stdout + run.stderr, run.returncode
        except subprocess.TimeoutExpired as exc:
            output, code = str(exc), 'TIMEOUT'
        log = local / 'tests.log'
        log.write_text(output, encoding='utf-8')
        results.append(dict(track_id=name, returncode=code, command=cmd, log=str(log.relative_to(ROOT)),
                            tail=output[-2500:]))
        print(name, code, output[-200:].strip(), flush=True)
        (CACHE / 'test-results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--tests', action='store_true')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    report = inventory()
    (CACHE / 'inventory.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2), flush=True)
    if args.tests:
        outcomes = tests()
        return 1 if any(x['returncode'] != 0 for x in outcomes) else 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
