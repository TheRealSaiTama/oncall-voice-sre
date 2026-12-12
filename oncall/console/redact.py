"""Last line of defence before anything leaves the Console API (Requirement 12.4).

Any string that equals or contains a secret is replaced by "***" as a whole, so no fragment of a key survives.
Secrets are the values of `.env` entries whose name looks secret (contains KEY, SECRET, TOKEN or PASSWORD), plus
the four API key env vars, at least MIN_LEN characters long. Other `.env` values such as GROQ_MODEL are settings
the console may show, so they are left alone.
"""
from __future__ import annotations

import os
import re
from typing import Any

from dotenv import dotenv_values

from ..config import ROOT

ENV_FILE = ROOT / ".env"                      # tests point this at a temporary file
KEYS = ("SIE_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "SARVAM_API_KEY")
SECRET_NAME = re.compile(r"KEY|SECRET|TOKEN|PASSWORD", re.IGNORECASE)
MIN_LEN = 8
MASK = "***"


def secret_values() -> set[str]:
    """Read fresh on every call, so a key rotated in .env or the environment is covered without a restart."""
    vals: set[str] = set()
    try:
        if ENV_FILE.is_file():
            vals.update(v for k, v in dotenv_values(ENV_FILE).items() if v and k and SECRET_NAME.search(k))
    except Exception:                         # an unreadable .env must not take the API down
        pass
    vals.update(v for v in (os.environ.get(k) for k in KEYS) if v)
    return {v for v in vals if len(v) >= MIN_LEN}


def redact(obj: Any, secrets: set[str] | None = None) -> Any:
    """A copy of `obj` (dicts, lists, tuples, strings, scalars) with every string that holds a secret masked.
    Dict keys are checked too."""
    secrets = secret_values() if secrets is None else secrets
    if not secrets:
        return obj
    return _walk(obj, tuple(secrets))


def _walk(x: Any, secrets: tuple[str, ...]) -> Any:
    if isinstance(x, str):
        return MASK if any(s in x for s in secrets) else x
    if isinstance(x, dict):
        return {_walk(k, secrets): _walk(v, secrets) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_walk(v, secrets) for v in x]
    return x
