"""Embedded PostgreSQL 16 for development and tests when Docker is not available.

    .venv\\Scripts\\python scripts\\dev_postgres.py start        (from backend/)
    .venv\\Scripts\\python scripts\\dev_postgres.py status
    .venv\\Scripts\\python scripts\\dev_postgres.py url [--test]  # full URL, password included
    .venv\\Scripts\\python scripts\\dev_postgres.py stop

* Binaries: the PostgreSQL 16 build shipped in the ``pgserver`` wheel (requirements-dev.txt).
  ``initdb`` / ``pg_ctl`` are driven directly because ``pgserver.get_server()`` listens on a random
  port and stops the server when Python exits; here the server listens on 127.0.0.1:54329 and
  keeps running in the background after ``start`` returns, until ``stop``.
* Data directory: ``<repo>/.tools/pgdata`` (gitignored), server log ``.tools/pgdata/server.log``.
* Credentials: ``POSTGRES_USER`` / ``POSTGRES_PASSWORD`` / ``POSTGRES_DB`` from the environment or
  the repository ``.env`` (run ``scripts/bootstrap_env.py`` first) - the same variables as docker
  compose, so ``DATABASE_URL`` from ``.env.example`` works unchanged. Password authentication
  (SCRAM-SHA-256), loopback only, time zone UTC (like the official Docker image).
* ``start`` also creates the databases ``<POSTGRES_DB>`` (app) and ``<POSTGRES_DB>_test``
  (``TEST_DATABASE_URL`` for ``pytest``).
* The password is fixed when the cluster is created: after changing ``POSTGRES_PASSWORD``, run
  ``stop`` and delete ``.tools/pgdata`` (this deletes the local database).
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

REPO_DIR = Path(__file__).resolve().parents[2]
PGDATA = REPO_DIR / ".tools" / "pgdata"
LOG_FILE = PGDATA / "server.log"
HOST = "127.0.0.1"
PORT = 54329
_CONF_MARKER = "# --- WASSEL CARE dev_postgres.py ---"


class DevPostgresError(RuntimeError):
    pass


def _pginstall() -> Path:
    spec = importlib.util.find_spec("pgserver")
    if spec is None or not spec.submodule_search_locations:
        raise DevPostgresError(
            "pgserver is not installed: "
            ".venv\\Scripts\\python -m pip install -r requirements-dev.txt"
        )
    return Path(next(iter(spec.submodule_search_locations))) / "pginstall"


def _bin(name: str) -> str:
    exe = _pginstall() / "bin" / name
    if sys.platform == "win32":
        exe = exe.with_suffix(".exe")
    if not exe.is_file():
        raise DevPostgresError(f"PostgreSQL binary not found: {exe}")
    return str(exe)


def _ensure_timezone_data() -> None:
    """The pgserver wheel ships without PostgreSQL's time-zone database (share/.../timezone), so
    even ``timezone = 'UTC'`` is rejected. The ``tzdata`` package holds the same IANA zones in the
    same compiled (TZif) format: copy them once into the wheel's share directory."""
    target = _pginstall() / "share" / "postgresql" / "timezone"
    if (target / "UTC").is_file():
        return
    spec = importlib.util.find_spec("tzdata")
    if spec is None or not spec.submodule_search_locations:
        raise DevPostgresError(
            "time-zone data missing: .venv\\Scripts\\python -m pip install tzdata"
        )
    source = Path(next(iter(spec.submodule_search_locations))) / "zoneinfo"
    shutil.copytree(
        source,
        target,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("*.py", "__pycache__", "*.zi", "*.tab", "zones"),
    )
    print(f"installed the IANA time-zone database for PostgreSQL in {target}")


def credentials() -> tuple[str, str, str]:
    values: dict[str, str | None] = {}
    env_file = REPO_DIR / ".env"
    if env_file.is_file():
        from dotenv import dotenv_values  # installed with pydantic-settings

        values = dotenv_values(env_file, encoding="utf-8")
    user = os.environ.get("POSTGRES_USER") or values.get("POSTGRES_USER") or "wassel"
    password = os.environ.get("POSTGRES_PASSWORD") or values.get("POSTGRES_PASSWORD") or ""
    database = os.environ.get("POSTGRES_DB") or values.get("POSTGRES_DB") or "wassel"
    if not password:
        raise DevPostgresError(
            "POSTGRES_PASSWORD is empty: run scripts/bootstrap_env.py to create the .env file."
        )
    return user, password, database


def database_url(database: str, *, hide_password: bool = False) -> str:
    user, password, _ = credentials()
    secret = "***" if hide_password else quote(password, safe="")
    return f"postgresql+psycopg://{quote(user, safe='')}:{secret}@{HOST}:{PORT}/{database}"


def _run(args: list[str], *, timeout: float = 180) -> subprocess.CompletedProcess[str]:
    # Temporary files instead of pipes: on Windows the server inherits pg_ctl's handles and a
    # pipe would never be closed while it runs (pgserver documents the same hang).
    with tempfile.TemporaryFile("w+") as out, tempfile.TemporaryFile("w+") as err:
        proc = subprocess.run(
            args, stdin=subprocess.DEVNULL, stdout=out, stderr=err, text=True, timeout=timeout
        )
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(args, proc.returncode, out.read(), err.read())


def is_running() -> bool:
    if not (PGDATA / "PG_VERSION").is_file():
        return False
    return _run([_bin("pg_ctl"), "status", "-D", str(PGDATA)], timeout=30).returncode == 0


def _init_cluster(user: str, password: str) -> None:
    PGDATA.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pwfile = Path(tmp) / "pw"
        pwfile.write_text(password, encoding="utf-8")
        result = _run(
            [
                _bin("initdb"),
                "-D",
                str(PGDATA),
                "-U",
                user,
                f"--pwfile={pwfile}",
                "--auth=scram-sha-256",
                "--encoding=UTF8",
            ]
        )
    if result.returncode != 0:
        raise DevPostgresError(f"initdb failed:\n{result.stdout}\n{result.stderr}")
    with (PGDATA / "postgresql.conf").open("a", encoding="utf-8") as conf:
        conf.write(
            f"\n{_CONF_MARKER}\nlisten_addresses = '{HOST}'\nport = {PORT}\n"
            "timezone = 'UTC'\nlog_timezone = 'UTC'\n"
        )


def _ensure_databases(user: str, password: str, names: list[str]) -> None:
    import psycopg
    from psycopg import sql

    with psycopg.connect(
        host=HOST, port=PORT, user=user, password=password, dbname="postgres", autocommit=True
    ) as conn:
        for name in names:
            exists = conn.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
            ).fetchone()
            if not exists:
                conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
                print(f"created database {name}")


def start() -> None:
    user, password, database = credentials()
    _ensure_timezone_data()
    if not (PGDATA / "PG_VERSION").is_file():
        print(f"initialising a new cluster in {PGDATA} ...")
        _init_cluster(user, password)
    if is_running():
        print("already running")
    else:
        result = _run(
            [_bin("pg_ctl"), "start", "-D", str(PGDATA), "-l", str(LOG_FILE), "-w", "-t", "120"]
        )
        if result.returncode != 0:
            tail = LOG_FILE.read_text(errors="replace")[-2000:] if LOG_FILE.exists() else ""
            raise DevPostgresError(f"pg_ctl start failed:\n{result.stdout}{result.stderr}\n{tail}")
    _ensure_databases(user, password, [database, f"{database}_test"])
    print(f"PostgreSQL running on {HOST}:{PORT} (data: {PGDATA}, log: {LOG_FILE})")
    print(f"  DATABASE_URL={database_url(database, hide_password=True)}")
    print(f"  TEST_DATABASE_URL={database_url(f'{database}_test', hide_password=True)}")
    print("Full URLs (password included): scripts/dev_postgres.py url [--test]")
    print("The server keeps running in the background; stop it with: scripts/dev_postgres.py stop")


def stop() -> None:
    if not is_running():
        print("not running")
        return
    result = _run([_bin("pg_ctl"), "stop", "-D", str(PGDATA), "-m", "fast", "-w", "-t", "60"])
    if result.returncode != 0:
        raise DevPostgresError(f"pg_ctl stop failed:\n{result.stdout}{result.stderr}")
    print("stopped")


def status() -> None:
    if not (PGDATA / "PG_VERSION").is_file():
        print(f"no cluster yet ({PGDATA}); run: scripts/dev_postgres.py start")
        return
    _, _, database = credentials()
    state = "running" if is_running() else "stopped"
    print(f"{state} - {database_url(database, hide_password=True)} (data: {PGDATA})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Embedded PostgreSQL 16 (pgserver binaries)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("start", help="initialise if needed and start in the background")
    sub.add_parser("stop", help="stop the server (fast shutdown)")
    sub.add_parser("status", help="show whether the server is running")
    url_parser = sub.add_parser("url", help="print the full SQLAlchemy URL (contains the password)")
    url_parser.add_argument("--test", action="store_true", help="URL of the test database")
    args = parser.parse_args(argv)
    try:
        if args.command == "start":
            start()
        elif args.command == "stop":
            stop()
        elif args.command == "status":
            status()
        else:
            _, _, database = credentials()
            print(database_url(f"{database}_test" if args.test else database))
    except DevPostgresError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
