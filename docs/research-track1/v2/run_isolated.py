"""Launch a v2 research job using the original shared cooperative compute lock.

No model inference is performed by this launcher itself. This is not a sandbox.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from scripts.research_track1.run_isolated import ComputeLease, child_environment, timestamp, write_json


def main(argv=None):
    manifest = json.loads(Path(__file__).with_name('manifest.json').read_text(encoding='utf-8'))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--track', required=True, choices=[t['id'] for t in manifest['tracks']])
    parser.add_argument('--resource', choices=['compute', 'none'], default='compute')
    parser.add_argument('--timeout', type=float, default=0)
    parser.add_argument('--threads', type=int, default=2)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if not 0 <= args.timeout <= 60 or not 1 <= args.threads <= 16:
        parser.error('timeout must be 0-60 seconds and threads 1-16')
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('Provide a child command after --')
    cache = ROOT / '.cache/research-track1' / args.track
    coordination = Path(os.environ.get('ACRE_RESEARCH_COORDINATION_ROOT', str(ROOT / '.cache/research-track1/coordination'))).resolve()
    run_id = uuid4().hex
    metadata = dict(format='acre.research.job/1', run_id=run_id, track_id=args.track,
                    started_at=timestamp(), launcher_pid=os.getpid(), resource=args.resource,
                    coordination_root=str(coordination), command=command, cwd=str(ROOT),
                    thread_limit=args.threads, status='WAITING', exit_code=None)
    report = cache / 'runs' / run_id / 'run.json'
    write_json(report, metadata)
    lease = ComputeLease(coordination, dict(track_id=args.track, run_id=run_id,
                                           pid=os.getpid(), acquired_at=timestamp()))
    started = time.monotonic()
    try:
        if args.resource == 'compute' and not lease.acquire(args.timeout):
            metadata.update(status='RESOURCE_BUSY', exit_code=75)
            print(f'Compute busy; continue independent work. Metadata: {report}', file=sys.stderr)
            return 75
        metadata.update(status='RUNNING', lease_wait_seconds=time.monotonic()-started)
        write_json(report, metadata)
        env = child_environment(ROOT, args.track, cache, args.threads)
        # Bytecode produced by importing the original runner remains v2-local too.
        result = subprocess.run(command, cwd=ROOT, env=env)
        metadata.update(status='SUCCEEDED' if result.returncode == 0 else 'FAILED', exit_code=result.returncode)
        return result.returncode
    except KeyboardInterrupt:
        metadata.update(status='INTERRUPTED', exit_code=130)
        return 130
    except Exception as exc:
        metadata.update(status='LAUNCH_ERROR', exit_code=1, error_type=type(exc).__name__)
        print(f'Launch error: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 1
    finally:
        lease.release()
        metadata.update(finished_at=timestamp(), elapsed_seconds=time.monotonic()-started)
        write_json(report, metadata)


if __name__ == '__main__':
    raise SystemExit(main())
