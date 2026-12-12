"""Minimal .env loader (no third-party dependency).

Loads PROJECT_ROOT/.env into os.environ for keys that are not already set.
Never prints values.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.config import PROJECT_ROOT


def load_dotenv(path: Path | None = None, *, override: bool = False) -> Path | None:
    """Parse KEY=VALUE lines from .env into the process environment."""
    env_path = path or (PROJECT_ROOT / ".env")
    if not env_path.is_file():
        return None

    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        if override or key not in os.environ:
            os.environ[key] = value
    return env_path
