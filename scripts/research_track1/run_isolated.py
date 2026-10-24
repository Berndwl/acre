"""Cooperative resource coordination for independent research tracks.

This is a scoped launcher and OS-lock protocol, not a filesystem sandbox or a
GPU-memory scheduler. Nonparticipating processes are intentionally untouched.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4


REPO = Path(__file__).resolve().parents[2]
BUSY = 75


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f'{path.name}.{os.getpid()}.{uuid4().hex}.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    os.replace(temporary, path)


class ComputeLease:
    def __init__(self, directory: Path, owner: dict):
        self.directory, self.owner = directory, owner
        self.file = None

    def acquire(self, timeout=0):
        self.directory.mkdir(parents=True, exist_ok=True)
        # Keep the lock file in place on release. Unlinking a locked file on
        # POSIX could create separate lock domains for waiting processes.
        self.file = (self.directory / 'compute.lock').open('a+b')
        if self.file.seek(0, os.SEEK_END) == 0:
            self.file.write(b'0')
            self.file.flush()
        deadline = time.monotonic() + timeout
        while True:
            try:
                if os.name == 'nt':
                    import msvcrt
                    self.file.seek(0)
                    msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except (BlockingIOError, OSError):
                if time.monotonic() >= deadline:
                    self.file.close()
                    self.file = None
                    return False
                time.sleep(min(.2, max(0, deadline - time.monotonic())))
        try:
            write_json(self.directory / 'owner.json', self.owner)
        except BaseException:
            self.release()
            raise
        return True

    def release(self):
        if self.file is None:
            return
        try:
            try:
                (self.directory / 'owner.json').unlink(missing_ok=True)
            except OSError:
                pass  # The OS lock, not this diagnostic file, is authoritative.
            if os.name == 'nt':
                import msvcrt
                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_UN)
        finally:
            self.file.close()
            self.file = None


def child_environment(workspace, track, cache, threads):
    env = dict(os.environ)
    for directory in ('tmp', 'pycache', 'pip', 'torch', 'inductor', 'cuda', 'datasets'):
        (cache / directory).mkdir(parents=True, exist_ok=True)
    env.update({
        'ACRE_RESEARCH_TRACK': track,
        'ACRE_RESEARCH_TRACK_DIR': str(workspace / 'research' / 'track1' / track),
        'ACRE_RESEARCH_CACHE': str(cache),
        'TMP': str(cache / 'tmp'), 'TEMP': str(cache / 'tmp'), 'TMPDIR': str(cache / 'tmp'),
        'PYTHONPYCACHEPREFIX': str(cache / 'pycache'), 'PYTHONDONTWRITEBYTECODE': '1',
        'PIP_CACHE_DIR': str(cache / 'pip'), 'TORCH_HOME': str(cache / 'torch'),
        'TORCHINDUCTOR_CACHE_DIR': str(cache / 'inductor'), 'CUDA_CACHE_PATH': str(cache / 'cuda'),
        'HF_DATASETS_CACHE': str(cache / 'datasets'),
        'OMP_NUM_THREADS': str(threads), 'MKL_NUM_THREADS': str(threads),
        'OPENBLAS_NUM_THREADS': str(threads), 'NUMEXPR_NUM_THREADS': str(threads),
    })
    # Preserve existing model-cache locations; disable implicit model downloads.
    env['HF_HUB_OFFLINE'] = '1'
    env['TRANSFORMERS_OFFLINE'] = '1'
    env['PYTHONPATH'] = os.pathsep.join([str(workspace / 'src'), str(workspace), env.get('PYTHONPATH', '')])
    return env


def main(argv=None):
    manifest = json.loads((REPO / 'docs/research-track1/manifest.json').read_text(encoding='utf-8'))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--track', required=True, choices=[t['id'] for t in manifest['tracks']] + ['integration'])
    parser.add_argument('--resource', choices=['compute', 'none'], default='compute')
    parser.add_argument('--timeout', type=float, default=0, help='Wait for lease, 0–60 seconds; busy exits 75.')
    parser.add_argument('--threads', type=int, default=2)
    parser.add_argument('--workspace', type=Path, default=REPO, help='Checkout root; defaults to this script repository.')
    parser.add_argument('--coordination-root', type=Path, default=None, help='Use the same absolute path for all cooperating worktrees.')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if not 0 <= args.timeout <= 60 or not 1 <= args.threads <= 16:
        parser.error('--timeout must be 0–60; --threads must be 1–16.')
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('Provide a child command after --.')
    workspace = args.workspace.resolve()
    if not workspace.is_dir():
        parser.error('Workspace must already exist.')
    coordination = (args.coordination_root or Path(os.environ.get('ACRE_RESEARCH_COORDINATION_ROOT', str(workspace / '.cache/research-track1/coordination')))).resolve()
    run_id = uuid4().hex
    cache = workspace / '.cache/research-track1' / args.track
    report = cache / 'runs' / run_id / 'run.json'
    metadata = dict(format='acre.research.job/1', run_id=run_id, track_id=args.track,
        started_at=timestamp(), launcher_pid=os.getpid(), resource=args.resource,
        coordination_root=str(coordination), command=command, cwd=str(workspace),
        thread_limit=args.threads, status='WAITING', exit_code=None)
    write_json(report, metadata)
    lease = ComputeLease(coordination, dict(track_id=args.track, run_id=run_id, pid=os.getpid(), acquired_at=timestamp()))
    started = time.monotonic()
    if args.resource == 'compute' and not lease.acquire(args.timeout):
        metadata.update(status='RESOURCE_BUSY', finished_at=timestamp(), exit_code=BUSY,
                        elapsed_seconds=time.monotonic() - started)
        write_json(report, metadata)
        print(f'Compute lease occupied; track {args.track} can continue independent work. Metadata: {report}', file=sys.stderr)
        return BUSY
    child = None
    try:
        metadata.update(status='RUNNING', lease_wait_seconds=time.monotonic() - started)
        write_json(report, metadata)
        env = child_environment(workspace, args.track, cache, args.threads)
        child = subprocess.Popen(command, cwd=workspace, env=env)
        metadata['child_pid'] = child.pid
        write_json(report, metadata)
        code = child.wait()
        metadata.update(status='SUCCEEDED' if code == 0 else 'FAILED', exit_code=code)
        return code
    except KeyboardInterrupt:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        metadata.update(status='INTERRUPTED', exit_code=130)
        return 130
    except Exception as error:
        metadata.update(status='LAUNCH_ERROR', exit_code=1, error_type=type(error).__name__)
        print(f'Child launch failed: {type(error).__name__}: {error}', file=sys.stderr)
        return 1
    finally:
        try:
            # A metadata/launch error must not release the lease while our own
            # child is still doing compute. Never touch unrelated processes.
            if child is not None and child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            metadata.update(finished_at=timestamp(), elapsed_seconds=time.monotonic() - started)
            write_json(report, metadata)
        finally:
            lease.release()


if __name__ == '__main__':
    raise SystemExit(main())
