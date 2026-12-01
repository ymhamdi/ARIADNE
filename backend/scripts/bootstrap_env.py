"""Create the repository-level ``.env`` from ``.env.example`` with fresh random secrets.

    .venv\\Scripts\\python scripts\\bootstrap_env.py          (from backend/)

* ``.env`` missing -> copied from ``.env.example``.
* ``JWT_SECRET_KEY``, ``DOCUMENT_ENCRYPTION_KEY`` and ``POSTGRES_PASSWORD`` get new random values
  when they are missing, empty or a known placeholder.
* Existing real values are NEVER changed (a new ``DOCUMENT_ENCRYPTION_KEY`` would make every stored
  document unreadable); suspicious ones are only reported.
* Secrets are never printed. Only the standard library and ``cryptography`` are needed.
"""

from __future__ import annotations

import argparse
import re
import secrets
import sys
from collections.abc import Callable
from pathlib import Path

from cryptography.fernet import Fernet

REPO_DIR = Path(__file__).resolve().parents[2]

GENERATORS: dict[str, Callable[[], str]] = {
    "JWT_SECRET_KEY": lambda: secrets.token_urlsafe(48),
    "DOCUMENT_ENCRYPTION_KEY": lambda: Fernet.generate_key().decode("ascii"),
    # URL-safe alphabet: usable verbatim inside DATABASE_URL.
    "POSTGRES_PASSWORD": lambda: secrets.token_urlsafe(24),
}
PLACEHOLDERS = {"", "change-me", "changeme", "change_me", "replace-me", "replace_me", "secret"}
_ASSIGNMENT = re.compile(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*=\s*)(.*?)\s*$")


def is_placeholder(value: str) -> bool:
    raw = value.strip().strip("'\"").strip()
    return raw.lower() in PLACEHOLDERS or (raw.startswith("<") and raw.endswith(">"))


def _check_existing(key: str, value: str) -> str | None:
    """A warning for an existing (kept) value that looks wrong, else None."""
    raw = value.strip().strip("'\"")
    if key == "DOCUMENT_ENCRYPTION_KEY":
        try:
            Fernet(raw.encode("ascii"))
        except (ValueError, TypeError):
            return "is not a valid Fernet key (kept unchanged: fix it by hand)"
    if key == "JWT_SECRET_KEY" and len(raw) < 32:
        return "is shorter than 32 characters (kept unchanged)"
    return None


def bootstrap(env_path: Path, example_path: Path) -> list[str]:
    """Create/complete ``env_path``. Returns human-readable actions (never secret values)."""
    actions: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
        actions.append(f"{env_path.name} already exists: completing missing secrets only")
    else:
        if not example_path.is_file():
            raise FileNotFoundError(f"{example_path} not found")
        lines = example_path.read_text(encoding="utf-8").splitlines()
        actions.append(f"created {env_path.name} from {example_path.name}")

    seen: set[str] = set()
    for index, line in enumerate(lines):
        match = _ASSIGNMENT.match(line)
        if not match or line.lstrip().startswith("#"):
            continue
        indent, key, equals, value = match.groups()
        if key not in GENERATORS:
            continue
        seen.add(key)
        if is_placeholder(value):
            lines[index] = f"{indent}{key}{equals}{GENERATORS[key]()}"
            actions.append(f"generated {key}")
        else:
            warning = _check_existing(key, value)
            actions.append(
                f"kept existing {key}" + (f" - WARNING: it {warning}" if warning else "")
            )
    for key in GENERATORS:
        if key not in seen:
            lines.append(f"{key}={GENERATORS[key]()}")
            actions.append(f"added missing {key}")

    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return actions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--env-file", type=Path, default=REPO_DIR / ".env")
    parser.add_argument("--example", type=Path, default=REPO_DIR / ".env.example")
    args = parser.parse_args(argv)
    try:
        actions = bootstrap(args.env_file, args.example)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for action in actions:
        print(f"- {action}")
    print(f"Done: {args.env_file} (secret values are never displayed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
