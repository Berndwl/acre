"""The launcher coordinates real processes without modifying shared source."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys


RUNNER = Path(__file__).resolve().parents[1] / 'run_isolated.py'
spec = importlib.util.spec_from_file_location('research_track1_runner', RUNNER)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def launch(workspace, track, code, *options):
    return subprocess.run([sys.executable, str(RUNNER), '--workspace', str(workspace), '--track', track,
                           *options, '--', sys.executable, '-c', code], capture_output=True, text=True, timeout=15)


def test_child_exit_environment_and_metadata_are_track_scoped(tmp_path):
    result = launch(tmp_path, 'h01_cns', "import os,json; print(json.dumps({k:os.environ[k] for k in ['ACRE_RESEARCH_TRACK','TEMP','OMP_NUM_THREADS','HF_HUB_OFFLINE']})); raise SystemExit(7)", '--resource', 'none')
    assert result.returncode == 7
    env = json.loads(result.stdout)
    assert env['ACRE_RESEARCH_TRACK'] == 'h01_cns' and env['OMP_NUM_THREADS'] == '2'
    assert env['HF_HUB_OFFLINE'] == '1'
    assert Path(env['TEMP']).is_relative_to(tmp_path / '.cache/research-track1/h01_cns')
    report = json.loads(next((tmp_path / '.cache/research-track1/h01_cns/runs').glob('*/run.json')).read_text())
    assert report['status'] == 'FAILED' and report['exit_code'] == 7
    assert not (tmp_path / 'src').exists()


def test_busy_compute_job_does_not_start_child_and_other_work_can_continue(tmp_path):
    lockdir = tmp_path / 'coordination'
    lease = module.ComputeLease(lockdir, {'track_id': 'test-holder'})
    assert lease.acquire()
    try:
        blocked = launch(tmp_path, 'h02_sgc', "print('SHOULD_NOT_START')", '--coordination-root', str(lockdir))
        assert blocked.returncode == 75 and 'SHOULD_NOT_START' not in blocked.stdout
        free = launch(tmp_path, 'h03_cev', "print('LIGHT_WORK')", '--coordination-root', str(lockdir), '--resource', 'none')
        assert free.returncode == 0 and 'LIGHT_WORK' in free.stdout
    finally:
        lease.release()
    success = launch(tmp_path, 'h02_sgc', "print('ACQUIRED')", '--coordination-root', str(lockdir))
    assert success.returncode == 0 and 'ACQUIRED' in success.stdout
    assert (lockdir / 'compute.lock').exists() and not (lockdir / 'owner.json').exists()


def test_os_releases_lease_after_holder_process_dies(tmp_path):
    lockdir = tmp_path / 'coordination'
    code = "import importlib.util,sys,time; from pathlib import Path; s=importlib.util.spec_from_file_location('r',sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); x=m.ComputeLease(Path(sys.argv[2]),{'track_id':'crash'}); assert x.acquire(); print('READY',flush=True); time.sleep(10)"
    holder = subprocess.Popen([sys.executable, '-c', code, str(RUNNER), str(lockdir)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == 'READY'
        holder.terminate()
        holder.wait(timeout=5)
        result = launch(tmp_path, 'h04_dbsa', "print('RECOVERED')", '--coordination-root', str(lockdir))
        assert result.returncode == 0 and 'RECOVERED' in result.stdout
    finally:
        if holder.poll() is None:
            holder.kill()
        holder.communicate(timeout=5)


def test_invalid_track_cannot_inject_output_path(tmp_path):
    result = launch(tmp_path, '../../foreign', "print('BAD')")
    assert result.returncode == 2 and not (tmp_path / '.cache').exists()


def test_manifest_prompts_have_disjoint_ownership_and_exist():
    root = RUNNER.parents[2]
    manifest = json.loads((root / 'docs/research-track1/manifest.json').read_text())
    assert len(manifest['tracks']) == 12
    assert len({t['workspace'] for t in manifest['tracks']}) == 12
    for track in manifest['tracks']:
        assert (root / track['prompt']).is_file()
        prompt = (root / track['prompt']).read_text(encoding='utf-8')
        assert track['workspace'] in prompt and 'COMMON.md' in prompt and 'research-track1.md' in prompt
