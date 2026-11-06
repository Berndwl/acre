"""Snipe-IT (https://snipeitapp.com) as a sandbox: a second real application, not looked at before this test.

Runs from the official Docker images, published on 127.0.0.1 only, with mail going to a log. MariaDB is the
hidden state: the explorer never reads it, the evaluator does. Its data lives on tmpfs, which keeps a reset
(restoring a dump) fast enough to run before every experiment, and makes the whole sandbox disposable.
"""
from __future__ import annotations

import base64
import subprocess
import time
from typing import Any, Dict, List
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

APP = "acre-snipeit"
DB = "acre-snipeit-db"
NETWORK = "acre-snipeit"
IMAGE = "snipe/snipe-it:latest"
DB_IMAGE = "mariadb:11.4.7"
PORT = 3112
BASE_URL = f"http://127.0.0.1:{PORT}"
# sandbox-only values; this sandbox holds nothing worth protecting
SANDBOX_PASSWORD = "sandbox-only-not-a-secret"
APP_KEY = "base64:" + base64.b64encode(b"sandbox-only-not-a-secret-012345").decode()
USERNAME = "sandbox"
DUMP = "/tmp/acre-seed.sql"
# bookkeeping that changes without the application's data changing
SKIP = {"migrations", "sessions", "cache", "cache_locks", "jobs", "failed_jobs", "job_batches", "password_resets",
        "password_reset_tokens", "login_attempts", "oauth_access_tokens", "oauth_auth_codes", "oauth_clients",
        "oauth_personal_access_clients", "oauth_refresh_tokens"}
DB_ENV = {"MYSQL_DATABASE": "snipeit", "MYSQL_USER": "snipeit", "MYSQL_PASSWORD": SANDBOX_PASSWORD,
          "MYSQL_ROOT_PASSWORD": SANDBOX_PASSWORD}
APP_ENV = {"APP_ENV": "production", "APP_DEBUG": "false", "APP_KEY": APP_KEY, "APP_URL": BASE_URL, "APP_LOCALE": "en-US",
           "APP_TIMEZONE": "UTC", "DB_CONNECTION": "mysql", "DB_HOST": DB, "DB_PORT": "3306", "DB_DATABASE": "snipeit",
           "DB_USERNAME": "snipeit", "DB_PASSWORD": SANDBOX_PASSWORD, "MAIL_MAILER": "log", "SECURE_COOKIES": "false",
           "SESSION_DRIVER": "file", "CACHE_DRIVER": "file", "QUEUE_DRIVER": "sync", "IMAGE_LIB": "gd"}


def _docker(*args: str, check: bool = True, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], check=check, capture_output=True, text=True, encoding="utf-8", **kwargs)


def _env(env: Dict[str, str]) -> List[str]:
    return [item for k, v in env.items() for item in ("-e", f"{k}={v}")]


def _running(name: str) -> bool:
    return bool(_docker("ps", "-q", "--filter", f"name=^{name}$").stdout.strip())


class SnipeIt:
    name = "snipeit"
    label = "Snipe-IT"
    base_url = BASE_URL

    def __init__(self) -> None:
        self.tables: List[str] = []

    def _sql(self, sql: str) -> str:
        return _docker("exec", DB, "mariadb", "-uroot", f"-p{SANDBOX_PASSWORD}", "-N", "--batch", "snipeit",
                       "-e", sql).stdout

    def up(self) -> None:
        if _docker("network", "ls", "-q", "--filter", f"name=^{NETWORK}$").stdout.strip() == "":
            _docker("network", "create", NETWORK)
        if not _running(DB):
            _docker("rm", "-f", DB, check=False)
            _docker("run", "-d", "--name", DB, "--network", NETWORK, "--tmpfs", "/var/lib/mysql", *_env(DB_ENV), DB_IMAGE)
        for _ in range(60):
            if _docker("exec", DB, "healthcheck.sh", "--connect", "--innodb_initialized", check=False).returncode == 0:
                break
            time.sleep(2)
        else:
            raise RuntimeError("database did not come up")
        if not _running(APP):
            _docker("rm", "-f", APP, check=False)
            _docker("run", "-d", "--name", APP, "--network", NETWORK, "-p", f"127.0.0.1:{PORT}:80", *_env(APP_ENV), IMAGE)
        for _ in range(120):
            try:
                urlopen(BASE_URL + "/login", timeout=5).read()
                break
            except HTTPError as exc:  # up, but not ready to serve this page yet
                if exc.code < 500:
                    break
                time.sleep(2)
            except (URLError, OSError):
                time.sleep(2)
        else:
            raise RuntimeError("Snipe-IT did not come up")
        self._seed()
        names = self._sql("select table_name from information_schema.tables where table_schema='snipeit'").split()
        self.tables = [t for t in names if t not in SKIP]

    def _artisan(self, *args: str) -> str:
        return _docker("exec", "-u", "docker", APP, "php", "/var/www/html/artisan", *args).stdout

    def _seed(self) -> None:
        self._artisan("migrate", "--force")
        count = self._sql("select count(*) from assets").strip()
        if count == "0":
            self._artisan("db:seed", "--force")  # the application's own demo data
        if self._sql(f"select count(*) from users where username='{USERNAME}'").strip() == "0":
            self._artisan("snipeit:create-admin", "--first_name=Sandbox", "--last_name=Admin",
                          "--email=sandbox@example.test", f"--username={USERNAME}", f"--password={SANDBOX_PASSWORD}")

    def sign_in(self, context) -> List[Dict[str, Any]]:
        """Set-up, not exploration: the explorer starts signed in with a sandbox admin account."""
        page = context.new_page()
        page.goto(BASE_URL + "/login")
        page.fill("input[name=username]", USERNAME)
        page.fill("input[name=password]", SANDBOX_PASSWORD)
        page.click("button[type=submit], #submit")
        page.wait_for_load_state()
        if "/login" in page.url or "/setup" in page.url:
            raise RuntimeError(f"sign-in failed, at {page.url}")
        page.close()
        return context.cookies()

    def snapshot(self) -> None:
        _docker("exec", DB, "sh", "-c", f"mariadb-dump -uroot -p{SANDBOX_PASSWORD} --single-transaction --skip-comments "
                                        f"snipeit > {DUMP}")

    def reset(self) -> None:
        _docker("exec", DB, "sh", "-c", f"mariadb -uroot -p{SANDBOX_PASSWORD} snipeit < {DUMP}")

    def state(self) -> Dict[str, Any]:
        names = ",".join(f"`{t}`" for t in self.tables)
        checksums = dict(line.split("\t")[:2] for line in self._sql(f"checksum table {names}").strip().splitlines())
        counts = " union all ".join(f"select '{t}', count(*) from `{t}`" for t in self.tables)
        result = {}
        for line in self._sql(counts).strip().splitlines():
            table, count = line.split("\t")
            result[table] = [int(count), checksums.get(f"snipeit.{table}")]
        return result

    def rows(self, table: str) -> List[List[Any]]:
        safe = "".join(c for c in table if c.isalnum() or c == "_")
        return [line.split("\t") for line in self._sql(f"select * from `{safe}`").splitlines()]

    def close(self) -> None:
        pass
