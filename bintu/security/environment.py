from __future__ import annotations

import os


def env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes"}


def is_production() -> bool:
    env = os.environ.get("BINTU_ENV", "").strip().lower()
    if env in {"production", "prod"}:
        return True
    return env_flag("RENDER")
