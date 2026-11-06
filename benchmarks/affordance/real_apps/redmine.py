"""Redmine (https://www.redmine.org) as a sandbox: a real application nobody here wrote.

Runs from the official Docker image, published on 127.0.0.1 only. The SQLite database is the hidden
state: the explorer never reads it, the evaluator does, so a reported success can be checked against
what the application actually stored. Reset restores a snapshot through SQLite's backup API, which is
fast enough to run before every experiment.
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List
from urllib.error import URLError
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
CONTAINER = "acre-redmine"
IMAGE = "redmine:6.0"
PORT = 3111
BASE_URL = f"http://127.0.0.1:{PORT}"
# a stable value so sessions survive a container restart; this sandbox holds nothing worth protecting
SECRET = "sandbox-only-not-a-secret-0123456789abcdef"
ENV = ["-e", f"REDMINE_SECRET_KEY_BASE={SECRET}"]


def _docker(*args: str, check: bool = True, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], check=check, capture_output=True, text=True, **kwargs)


class Redmine:
    base_url = BASE_URL

    def __init__(self) -> None:
        self.worker = None

    def up(self) -> None:
        running = _docker("ps", "-q", "--filter", f"name=^{CONTAINER}$").stdout.strip()
        if not running:
            _docker("rm", "-f", CONTAINER, check=False)
            _docker("run", "-d", "--name", CONTAINER, "-p", f"127.0.0.1:{PORT}:3000", *ENV, IMAGE)
        for _ in range(60):
            try:
                urlopen(BASE_URL + "/", timeout=3).read()
                break
            except (URLError, OSError):
                time.sleep(2)
        else:
            raise RuntimeError("Redmine did not come up")
        self._seed()
        _docker("cp", str(HERE / "db_worker.rb"), f"{CONTAINER}:/tmp/db_worker.rb")
        self.worker = subprocess.Popen(
            ["docker", "exec", "-i", "-u", "redmine", CONTAINER, "bundle", "exec", "ruby", "/tmp/db_worker.rb"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def _seed(self) -> None:
        # as the app's own user: files created as root would lock the running server out of its database
        rails = ["exec", "-u", "redmine", "-e", "RAILS_ENV=production", "-e", "REDMINE_LANG=en",
                 "-e", f"SECRET_KEY_BASE={SECRET}", CONTAINER]
        probe = "print Tracker.count"
        if _docker(*rails, "bin/rails", "runner", probe).stdout.strip().endswith("0"):
            _docker(*rails, "bundle", "exec", "rake", "redmine:load_default_data")
        _docker("cp", str(HERE / "redmine_seed.rb"), f"{CONTAINER}:/tmp/redmine_seed.rb")
        _docker(*rails, "bin/rails", "runner", "/tmp/redmine_seed.rb")

    def sign_in(self, context) -> List[Dict[str, Any]]:
        """Set-up, not exploration: the explorer starts signed in with the image's default test account."""
        page = context.new_page()
        page.goto(BASE_URL + "/login")
        page.fill("#username", "admin")
        page.fill("#password", "admin")
        page.click("#login-submit")
        page.wait_for_load_state()
        if "/login" in page.url:
            raise RuntimeError("sign-in failed")
        page.close()
        return context.cookies()

    def _ask(self, command: str) -> Any:
        self.worker.stdin.write(command + "\n")
        self.worker.stdin.flush()
        answer = json.loads(self.worker.stdout.readline())
        if "error" in answer:
            raise RuntimeError(answer["error"])
        return answer["ok"]

    def snapshot(self) -> None:
        self._ask("snapshot")

    def reset(self) -> None:
        self._ask("reset")

    def state(self) -> Dict[str, Any]:
        return self._ask("state")

    def rows(self, table: str) -> List[List[Any]]:
        return self._ask(f"rows {table}")

    def close(self) -> None:
        if self.worker:
            self.worker.stdin.close()
            self.worker.wait(timeout=10)
            self.worker = None


def changed_tables(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, int]:
    """Table -> change in row count, for every table whose contents differ."""
    return {t: after[t][0] - before.get(t, [0])[0] for t in after if after[t] != before.get(t)}
